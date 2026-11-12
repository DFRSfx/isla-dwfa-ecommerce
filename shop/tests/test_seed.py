"""
O seed é o que a verificação da Ficha 04 usa (40 produtos, `SKU-0000` → 10, a `ana`
com 10 encomendas). Corre-o duas vezes: tem de ser idempotente e nunca depender de IDs.
· The Ficha 04 checks rely on the seed; running it twice must give the same data.
"""

from decimal import Decimal

import pytest
from django.core.management import call_command

from shop.models import Order, Payment, Product


@pytest.fixture
def seeded(db):
    call_command("seed", verbosity=0)
    call_command("seed", verbosity=0)


@pytest.mark.django_db
def test_seed_catalogue_matches_ficha_04(seeded):
    assert Product.objects.count() == 40
    assert Product.objects.filter(sku__icontains="SKU-0000").count() == 10


@pytest.mark.django_db
def test_seed_gives_ana_exactly_her_ten_orders(seeded):
    ana_orders = Order.objects.filter(customer__user__username="ana")
    assert ana_orders.count() == 10
    assert all(o.shipping_address.startswith("Morada de entrega da Ana") for o in ana_orders)


@pytest.mark.django_db
def test_seed_payment_amount_matches_order_total(seeded):
    for payment in Payment.objects.select_related("order").prefetch_related("order__items"):
        expected = sum(
            (i.quantity * i.unit_price for i in payment.order.items.all()), Decimal("0.00")
        )
        assert payment.amount == expected, payment.order.shipping_address
