from decimal import Decimal

from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework import exceptions, status

from core.metrics import ORDERS_PAID
from core.services import log_audit

from .models import (
    Category,
    Coupon,
    Customer,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentStatus,
    Product,
)
from .tasks import send_order_receipt


class OrderConflictError(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Order cannot be processed in its current status."
    default_code = "order_conflict"


def categories_with_counts():
    """Returns Category queryset annotated with products count 'n' in a single query."""
    return Category.objects.annotate(n=Count("products")).order_by("name")


@transaction.atomic
def create_order_with_items(customer, shipping_address, items_data):
    """Creates an order with order items atomically.

    If an item quantity exceeds product stock or causes an error,
    the transaction is rolled back and nothing is persisted.
    """
    order = Order.objects.create(
        customer=customer,
        shipping_address=shipping_address,
        status=OrderStatus.PENDING,
    )

    for item in items_data:
        # Lock the product row so concurrent orders cannot oversell it
        product = Product.objects.select_for_update().get(pk=item["product"].pk)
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
        product.stock -= quantity
        product.save(update_fields=["stock"])

    return order


def pay_order(order: Order) -> Order:
    """Transitions order to PAID status and records a Payment.

    Raises OrderConflictError if order is not PENDING.

    The order row is locked (select_for_update) so two concurrent requests
    cannot both see PENDING and pay twice. An existing pending Payment
    (e.g. created by the seed) is completed instead of creating a second one,
    since Payment.order is a OneToOneField.
    """
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != OrderStatus.PENDING:
            raise OrderConflictError(
                f"Order #{order.pk} cannot be paid because status is '{order.status}'."
                " Only pending orders can be paid."
            )

        payment = Payment.objects.select_for_update().filter(order=order).first()
        if payment is not None and payment.status != PaymentStatus.PENDING:
            raise OrderConflictError(
                f"Order #{order.pk} already has a payment with status '{payment.status}'."
            )

        order.status = OrderStatus.PAID
        order.save(update_fields=["status", "updated_at"])

        # Calculate subtotal and apply coupon discount if present.
        # Lock the coupon row so concurrent payments sharing the last use return 409 Conflict
        # instead of violating shop_coupon_times_used_lte_max (IntegrityError -> 500).
        subtotal = sum(item.quantity * item.unit_price for item in order.items.all())
        discount = Decimal("0.00")
        coupon_code = None
        if order.coupon_id is not None:
            coupon = Coupon.objects.select_for_update().get(pk=order.coupon_id)
            if coupon.times_used >= coupon.max_uses:
                raise OrderConflictError(
                    f"Coupon '{coupon.code}' has reached its maximum number of uses."
                )
            discount = (subtotal * Decimal(coupon.discount_percent) / Decimal(100)).quantize(
                Decimal("0.01")
            )
            coupon.times_used += 1
            coupon.save(update_fields=["times_used"])
            coupon_code = coupon.code

        total = max(Decimal("0.00"), subtotal - discount)
        if payment is None:
            payment = Payment(order=order, provider="stripe")
        payment.amount = total
        payment.status = PaymentStatus.COMPLETED
        payment.metadata = {
            **payment.metadata,
            "paid_via_action": True,
            "subtotal": str(subtotal),
            "discount": str(discount),
            "coupon": coupon_code,
        }
        payment.save()

        log_audit(
            action="order.paid",
            resource_type="Order",
            resource_id=order.pk,
            user=order.customer.user,
            details={"total": str(total), "provider": payment.provider},
        )

        # O recibo só entra na fila depois do COMMIT: um .delay() aqui dentro podia chegar
        # ao worker antes do commit (lia a encomenda ainda pendente) ou ficar na fila de um
        # pagamento revertido · the receipt is queued only after COMMIT: a .delay() in here
        # could reach the worker before the commit (still-pending order) or outlive a
        # rolled-back payment
        order_id = order.pk
        has_coupon = "true" if order.coupon_id else "false"

        def _after_commit() -> None:
            send_order_receipt.delay(order_id)
            ORDERS_PAID.labels(has_coupon=has_coupon).inc()

        transaction.on_commit(_after_commit)

    return order


def delete_order(order: Order) -> None:
    """Deletes a PENDING order, returning its items' quantities to stock and removing
    its pending Payment (e.g. created by the seed). Payment.order is PROTECT, so
    without this a seeded order raised ProtectedError (500).
    Raises OrderConflictError (409) for any other status: paid/shipped orders are
    financial history and are cancelled, not deleted.
    """
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != OrderStatus.PENDING:
            raise OrderConflictError(
                f"Order #{order.pk} cannot be deleted because status is '{order.status}'."
                " Only pending orders can be deleted."
            )

        payment = Payment.objects.select_for_update().filter(order=order).first()
        if payment is not None:
            if payment.status != PaymentStatus.PENDING:
                raise OrderConflictError(
                    f"Order #{order.pk} has a payment with status '{payment.status}'."
                )
            payment.delete()

        item_count = 0
        for item in order.items.all():
            product = Product.objects.select_for_update().get(pk=item.product_id)
            product.stock += item.quantity
            product.save(update_fields=["stock"])
            item_count += 1

        order_id = order.pk
        user = order.customer.user
        order.delete()

        log_audit(
            action="order.deleted",
            resource_type="Order",
            resource_id=order_id,
            user=user,
            details={"restored_items": item_count},
        )


def customer_has_purchased_product(customer: Customer, product: Product) -> bool:
    """Verifica se o cliente comprou e pagou pelo produto em encomendas anteriores."""
    return OrderItem.objects.filter(
        order__customer=customer,
        order__status__in=[OrderStatus.PAID, OrderStatus.SHIPPED],
        product=product,
    ).exists()


def validate_coupon_code(code: str, customer: Customer | None = None) -> Coupon:
    """Valida um cupão de desconto por código:
    - Existência;
    - Ativo;
    - Janela de validade temporal (valid_from <= now <= valid_to);
    - Limite de utilizações (times_used < max_uses);
    - Regra 'uma vez por cliente' se customer for fornecido.
    """
    if not code:
        raise exceptions.ValidationError({"code": "Coupon code is required."})

    coupon = Coupon.objects.filter(code__iexact=code.strip()).first()
    if not coupon:
        raise exceptions.ValidationError({"code": "Coupon not found."})

    now = timezone.now()
    if not coupon.is_active:
        raise exceptions.ValidationError({"code": "Coupon is inactive."})
    if coupon.valid_from > now:
        raise exceptions.ValidationError({"code": "Coupon is not yet active."})
    if coupon.valid_to < now:
        raise exceptions.ValidationError({"code": "Coupon has expired."})
    if coupon.times_used >= coupon.max_uses:
        raise exceptions.ValidationError(
            {"code": "Coupon usage limit has been reached for this coupon."}
        )

    if customer:
        can_use, msg = coupon.can_be_used_by(customer)
        if not can_use:
            raise exceptions.ValidationError({"code": msg})

    return coupon
