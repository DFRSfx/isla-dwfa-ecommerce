from decimal import Decimal

from django.db.models import DecimalField, F, Prefetch, Sum
from django.db.models.functions import Coalesce
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .filters import OrderFilter, ProductFilter
from .models import Category, Customer, Order, OrderItem, Payment, Product
from .permissions import IsGestor, IsGestorOrReadOnly, IsOwnerOrGestor, is_gestor
from .serializers import (
    CategorySerializer,
    CustomerSerializer,
    GestorOrderSerializer,
    OrderItemSerializer,
    OrderSerializer,
    PaymentSerializer,
    ProductSerializer,
)
from .services import delete_order, pay_order


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for categories.
    Customers/clients cannot modify categories via API.
    """

    # Reaberto de propósito: o catálogo é público e este ViewSet é só de leitura
    # Reopened on purpose: the catalog is public and this ViewSet is read-only
    permission_classes = [AllowAny]
    queryset = Category.objects.all()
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
        line = F("items__quantity") * F("items__unit_price")
        orders = Order.objects.all()
        if getattr(self, "swagger_fake_view", False):
            # Geração do schema OpenAPI corre sem utilizador · schema generation has no user
            return orders.none()
        if not is_gestor(self.request.user):
            # Camada 1: um cliente só vê as suas · layer 1: a customer only sees their own
            orders = orders.filter(customer__user=self.request.user)
        return (
            orders.select_related("customer__user")
            .prefetch_related(Prefetch("items", items))
            .annotate(
                total=Coalesce(
                    Sum(line),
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
