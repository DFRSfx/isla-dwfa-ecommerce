from decimal import Decimal

from django.db.models import DecimalField, F, Prefetch, Sum
from django.db.models.functions import Coalesce
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .filters import OrderFilter, ProductFilter
from .models import Category, Customer, Order, OrderItem, Payment, Product
from .serializers import (
    CategorySerializer,
    CustomerSerializer,
    OrderItemSerializer,
    OrderSerializer,
    PaymentSerializer,
    ProductSerializer,
)
from .services import pay_order


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for categories.
    Customers/clients cannot modify categories via API.
    """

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

    serializer_class = ProductSerializer
    filterset_class = ProductFilter
    search_fields = ["name", "description", "sku"]
    ordering_fields = ["price", "created_at", "name", "stock"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Product.objects.select_related("category")


class CustomerViewSet(viewsets.ModelViewSet):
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
    """

    serializer_class = OrderSerializer
    filterset_class = OrderFilter
    ordering_fields = ["created_at", "total"]
    ordering = ["-created_at"]

    def get_queryset(self):
        items = OrderItem.objects.select_related("product")
        line = F("items__quantity") * F("items__unit_price")
        return (
            Order.objects.select_related("customer__user")
            .prefetch_related(Prefetch("items", items))
            .annotate(
                total=Coalesce(
                    Sum(line),
                    Decimal("0.00"),
                    output_field=DecimalField(max_digits=10, decimal_places=2),
                )
            )
        )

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
    serializer_class = OrderItemSerializer
    filterset_fields = ["order", "product"]
    ordering_fields = ["quantity", "unit_price"]
    ordering = ["id"]

    def get_queryset(self):
        return OrderItem.objects.select_related("order", "product")


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    filterset_fields = ["status", "provider", "order"]
    ordering_fields = ["created_at", "amount"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Payment.objects.select_related("order")
