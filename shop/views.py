from decimal import Decimal

from django.db.models import Count, DecimalField, F, OuterRef, Prefetch, Subquery, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.services import log_audit

from .filters import CouponFilter, OrderFilter, ProductFilter, ReviewFilter
from .media import clear_product_image, set_product_image
from .models import Category, Coupon, Customer, Order, OrderItem, Payment, Product, Review
from .permissions import (
    IsCouponManagerOrEligibleCustomer,
    IsGestor,
    IsGestorOrReadOnly,
    IsOwnerOrGestor,
    IsReviewOwnerOrGestorOrReadOnly,
    is_gestor,
)
from .reports import enqueue_orders_report, task_status_for
from .serializers import (
    CategorySerializer,
    CouponSerializer,
    CouponValidateResponseSerializer,
    CouponValidateSerializer,
    CustomerSerializer,
    FeaturedCouponSerializer,
    GestorOrderSerializer,
    OrderItemSerializer,
    OrderSerializer,
    PaymentSerializer,
    ProductImageUploadSerializer,
    ProductSerializer,
    ReviewSerializer,
    TaskAcceptedSerializer,
    TaskStatusSerializer,
)
from .services import delete_order, pay_order, validate_coupon_code


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for categories.
    Customers/clients cannot modify categories via API.
    """

    # Reaberto de propósito: o catálogo é público e este ViewSet é só de leitura
    # Reopened on purpose: the catalog is public and this ViewSet is read-only
    permission_classes = [AllowAny]
    queryset = Category.objects.annotate(product_count=Count("products"))
    serializer_class = CategorySerializer
    search_fields = ["name", "slug"]
    ordering_fields = ["name"]
    ordering = ["name"]


class ProductViewSet(viewsets.ModelViewSet):
    """
    Endpoint for products with filtering, search, ordering, and pagination.
    Avoids N+1 queries by selecting related category.
    """

    # Leituras públicas (montra), escrita só para gestores · public reads, gestores write
    permission_classes = [IsGestorOrReadOnly]
    serializer_class = ProductSerializer
    filterset_class = ProductFilter
    search_fields = ["name", "description", "sku"]
    ordering_fields = ["price", "created_at", "name", "stock"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Product.objects.select_related("category")

    @extend_schema(
        request={"multipart/form-data": ProductImageUploadSerializer},
        responses={200: ProductSerializer, 400: OpenApiResponse(description="Invalid image")},
        description=(
            "Uploads (or replaces) the product image. JPEG/PNG up to 5 MB; the server "
            "stores the original and generates WebP derivatives (1200px detail, 400px thumb)."
        ),
    )
    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def image(self, request, pk=None):
        product = self.get_object()
        upload = ProductImageUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        set_product_image(product, upload.validated_data["image"])
        log_audit("product.image_updated", "product", product.pk, user=request.user)
        return Response(self.get_serializer(product).data)

    @extend_schema(request=None, responses={200: ProductSerializer})
    @image.mapping.delete
    def delete_image(self, request, pk=None):
        product = self.get_object()
        clear_product_image(product)
        log_audit("product.image_deleted", "product", product.pk, user=request.user)
        return Response(self.get_serializer(product).data)


class CustomerViewSet(viewsets.ModelViewSet):
    # Dados pessoais de todos os clientes: só gestores · every customer's PII: gestores only
    permission_classes = [IsGestor]
    serializer_class = CustomerSerializer
    search_fields = ["user__username", "user__email", "phone"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Customer.objects.select_related("user")


class OrderViewSet(viewsets.ModelViewSet):
    """
    Order endpoint with optimized prefetching and annotated total to prevent N+1.
    Includes custom non-CRUD action: /api/v1/orders/{id}/pay/

    Two authorization layers: get_queryset() only returns the caller's orders
    (gestores see all), so another customer's order is 404; IsOwnerOrGestor
    re-checks ownership per object on retrieve/update/destroy/pay.
    """

    permission_classes = [IsAuthenticated, IsOwnerOrGestor]
    serializer_class = OrderSerializer
    filterset_class = OrderFilter
    ordering_fields = ["created_at", "total"]
    ordering = ["-created_at"]

    def get_queryset(self):
        items = OrderItem.objects.select_related("product")
        # Subquery correlacionada: calcula o total só para as 20 encomendas da página,
        # evitando o JOIN + GROUP BY sobre toda a tabela antes do LIMIT (Ficha 06).
        total_subquery = Subquery(
            OrderItem.objects.filter(order=OuterRef("pk"))
            .values("order")
            .annotate(s=Sum(F("quantity") * F("unit_price")))
            .values("s")[:1],
            output_field=DecimalField(max_digits=10, decimal_places=2),
        )
        orders = Order.objects.all()
        if getattr(self, "swagger_fake_view", False):
            # Geração do schema OpenAPI corre sem utilizador · schema generation has no user
            return orders.none()
        if not is_gestor(self.request.user):
            # Camada 1: um cliente só vê as suas · layer 1: a customer only sees their own
            orders = orders.filter(customer__user=self.request.user)
        return (
            orders.select_related("customer__user", "coupon")
            .prefetch_related(Prefetch("items", items))
            .annotate(
                total=Coalesce(
                    total_subquery,
                    Decimal("0.00"),
                    output_field=DecimalField(max_digits=10, decimal_places=2),
                )
            )
        )

    def get_serializer_class(self):
        # Gestores podem mudar o status; clientes não · gestores may write status; customers not
        if is_gestor(self.request.user):
            return GestorOrderSerializer
        return OrderSerializer

    def perform_create(self, serializer):
        # O cliente vem do token, nunca do corpo do pedido · customer comes from the token,
        # never from the request body
        customer, _ = Customer.objects.get_or_create(user=self.request.user)
        serializer.save(customer=customer)

    @extend_schema(
        responses={
            204: None,
            409: OpenApiResponse(description="Only pending orders can be deleted"),
        },
    )
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        # Só pendentes; devolve o stock e apaga o pagamento pendente (409 nos outros estados)
        # Pending only; restores stock and drops the pending payment (409 otherwise)
        delete_order(instance)

    @extend_schema(
        request=None,
        responses={
            200: OrderSerializer,
            409: OpenApiResponse(description="Order cannot be paid in its current status"),
        },
    )
    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        order = pay_order(self.get_object())
        # Refresh queryset with annotations for serializer
        order = self.get_queryset().get(pk=order.pk)
        return Response(OrderSerializer(order).data)


class OrderItemViewSet(viewsets.ModelViewSet):
    # Linhas avulsas de qualquer encomenda: só gestores; clientes usam a criação aninhada
    # Loose lines of any order: gestores only; customers use nested order creation
    permission_classes = [IsGestor]
    serializer_class = OrderItemSerializer
    filterset_fields = ["order", "product"]
    ordering_fields = ["quantity", "unit_price"]
    ordering = ["id"]

    def get_queryset(self):
        return OrderItem.objects.select_related("order", "product")


class PaymentViewSet(viewsets.ModelViewSet):
    # Pagamentos de todos: só gestores; clientes pagam via /orders/{id}/pay/
    # Everyone's payments: gestores only; customers pay through /orders/{id}/pay/
    permission_classes = [IsGestor]
    serializer_class = PaymentSerializer
    filterset_fields = ["status", "provider", "order"]
    ordering_fields = ["created_at", "amount"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Payment.objects.select_related("order")


class ReviewViewSet(viewsets.ModelViewSet):
    """
    Recurso de Membro 1: Avaliações de Produtos
    - Leitura pública (montra da loja com paginação e ordenação por estrelas);
    - Criação apenas para clientes autenticados que compraram o produto;
    - Atualização e remoção restritas ao autor da avaliação ou a gestores;
    - Evita N+1 através de select_related("product", "customer__user").
    """

    permission_classes = [IsReviewOwnerOrGestorOrReadOnly]
    serializer_class = ReviewSerializer
    filterset_class = ReviewFilter
    search_fields = ["title", "comment", "product__name"]
    ordering_fields = ["rating", "created_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Review.objects.select_related("product", "customer__user")

    def perform_create(self, serializer):
        customer, _ = Customer.objects.get_or_create(user=self.request.user)
        instance = serializer.save(customer=customer)
        log_audit(
            action="review.created",
            resource_type="Review",
            resource_id=instance.pk,
            user=self.request.user,
            details={"product_id": instance.product_id, "rating": instance.rating},
        )

    def perform_destroy(self, instance):
        instance_id = instance.pk
        instance.delete()
        log_audit(
            action="review.deleted",
            resource_type="Review",
            resource_id=instance_id,
            user=self.request.user,
        )


class CouponViewSet(viewsets.ModelViewSet):
    """
    Recurso de Membro 2: Cupões de Desconto
    - Gestão completa (CRUD) restrita aos gestores (IsGestor);
    - Regra por objeto: clientes elegíveis podem consultar cupões que usaram ou válidos;
    - Ação personalizada /validate/ acessível a clientes autenticados com regra de 1x por cliente.
    """

    permission_classes = [IsCouponManagerOrEligibleCustomer]
    serializer_class = CouponSerializer
    filterset_class = CouponFilter
    search_fields = ["code"]
    ordering_fields = ["created_at", "discount_percent", "valid_to"]
    ordering = ["-created_at"]
    queryset = Coupon.objects.all()

    def get_queryset(self):
        """1ª camada anti-IDOR: clientes só veem cupões usados por si (ou em destaque)."""
        qs = super().get_queryset()
        user = self.request.user
        if is_gestor(user):
            return qs
        if not user or not user.is_authenticated:
            return qs.none()
        return qs.filter(orders__customer__user=user).distinct()

    @extend_schema(
        request=CouponValidateSerializer,
        responses={
            200: CouponValidateResponseSerializer,
            400: OpenApiResponse(description="Invalid or expired coupon"),
        },
    )
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def validate(self, request):
        serializer = CouponValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        customer = (
            getattr(request.user, "customer", None)
            or Customer.objects.filter(user=request.user).first()
        )
        coupon = validate_coupon_code(serializer.validated_data["code"], customer=customer)
        log_audit(
            action="coupon.validated",
            resource_type="Coupon",
            resource_id=coupon.code,
            user=request.user,
            details={"discount_percent": coupon.discount_percent},
        )
        return Response(
            {
                "valid": True,
                "id": coupon.id,
                "code": coupon.code,
                "discount_percent": coupon.discount_percent,
                "valid_until": coupon.valid_to,
            }
        )

    @extend_schema(
        responses={
            200: FeaturedCouponSerializer,
            204: OpenApiResponse(description="No active featured coupon"),
        }
    )
    @action(detail=False, methods=["get"], permission_classes=[AllowAny])
    def featured(self, request):
        """Cupão atualmente em destaque na barra da loja (público; só se estiver válido)."""
        coupon = Coupon.objects.filter(is_featured=True, is_active=True).first()
        if coupon is None or not coupon.is_valid():
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response({"code": coupon.code, "discount_percent": coupon.discount_percent})


class OrdersReportView(APIView):
    """POST /api/v1/reports/orders/ — só enfileira o relatório e responde 202 (Ficha 05).

    Only enqueues the report and answers 202 with the status URL and a Location header.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={202: TaskAcceptedSerializer})
    def post(self, request):
        task_id = enqueue_orders_report(request.user)
        status_url = reverse("task-status", kwargs={"task_id": task_id})
        return Response(
            {"id": task_id, "status_url": status_url},
            status=status.HTTP_202_ACCEPTED,
            headers={"Location": status_url},
        )


class TaskStatusView(APIView):
    """GET /api/v1/tasks/<id>/ — estado e progresso; 404 a tarefas alheias (Ficha 05).

    State and progress; 404 for unknown tasks and for someone else's.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={
            200: TaskStatusSerializer,
            404: OpenApiResponse(description="Unknown task, or owned by someone else"),
        }
    )
    def get(self, request, task_id):
        return Response(task_status_for(request.user, task_id))
