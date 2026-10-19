from django.db import transaction
from django.db.models import Count
from rest_framework import exceptions, status

from .models import Category, Order, OrderItem, OrderStatus, Payment, PaymentStatus


class OrderConflictError(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Order cannot be processed in its current status."
    default_code = "order_conflict"


def categories_with_counts():
    """Returns Category queryset annotated with products count 'n' in a single query."""
    return Category.objects.annotate(n=Count("products")).order_by("name")


@transaction.atomic
def create_order_with_items(customer, shipping_address, items_data):
    """
    Creates an order with order items atomically.
    If an item quantity exceeds product stock or causes an error,
    the transaction is rolled back and nothing is persisted.
    """
    order = Order.objects.create(
        customer=customer,
        shipping_address=shipping_address,
        status=OrderStatus.PENDING,
    )

    for item in items_data:
        product = item["product"]
        quantity = item["quantity"]
        if quantity > product.stock:
            raise ValueError(
                f"Insufficient stock for product {product.name} (stock: {product.stock})"
            )

        OrderItem.objects.create(
            order=order,
            product=product,
            quantity=quantity,
            unit_price=product.price,
        )

    return order


def pay_order(order: Order) -> Order:
    """
    Transitions order to PAID status and records a Payment.
    Raises OrderConflictError if order is not PENDING.
    """
    if order.status != OrderStatus.PENDING:
        raise OrderConflictError(
            f"Order #{order.pk} cannot be paid because status is '{order.status}'."
            " Only pending orders can be paid."
        )

    with transaction.atomic():
        order.status = OrderStatus.PAID
        order.save(update_fields=["status", "updated_at"])

        # Calculate total
        total = sum(item.quantity * item.unit_price for item in order.items.all())
        Payment.objects.create(
            order=order,
            amount=total,
            status=PaymentStatus.COMPLETED,
            provider="stripe",
            metadata={"paid_via_action": True},
        )

    return order
