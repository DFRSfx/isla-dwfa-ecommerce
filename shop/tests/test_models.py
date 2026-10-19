from decimal import Decimal

import pytest
from django.db import IntegrityError

from shop.factories import (
    CategoryFactory,
    CustomerFactory,
    OrderFactory,
    ProductFactory,
)
from shop.models import Order, OrderItem
from shop.services import categories_with_counts, create_order_with_items


@pytest.mark.django_db
def test_order_item_unique_constraint_raises_integrity_error():
    """
    Test 1 (Constraint):
    Attempting to create duplicate OrderItem for the same (order, product)
    violates UniqueConstraint and raises IntegrityError.
    """
    order = OrderFactory()
    product = ProductFactory()
    OrderItem.objects.create(order=order, product=product, quantity=1, unit_price=Decimal("10.00"))

    with pytest.raises(IntegrityError):
        OrderItem.objects.create(
            order=order, product=product, quantity=2, unit_price=Decimal("10.00")
        )


@pytest.mark.django_db
def test_category_list_with_counts_has_no_n_plus_one(django_assert_num_queries):
    """
    Test 2 (Queries):
    Listing categories with product counts runs in <= 2 queries (here exactly 1 query via annotate).
    """
    for category in CategoryFactory.create_batch(5):
        ProductFactory.create_batch(4, category=category)

    with django_assert_num_queries(1):
        rows = list(categories_with_counts())

    assert len(rows) == 5
    assert all(r.n == 4 for r in rows)


@pytest.mark.django_db
def test_failed_transaction_leaves_no_row():
    """
    Test 3 (Transaction):
    An atomic transaction that encounters a validation/stock error rolls back completely
    and leaves no Order or OrderItem in the database.
    """
    customer = CustomerFactory()
    product_in_stock = ProductFactory(stock=10)
    product_out_of_stock = ProductFactory(stock=2)

    initial_orders = Order.objects.count()
    initial_items = OrderItem.objects.count()

    items_data = [
        {"product": product_in_stock, "quantity": 3},
        {"product": product_out_of_stock, "quantity": 10},  # Fails: 10 > 2
    ]

    with pytest.raises(ValueError, match="Insufficient stock"):
        create_order_with_items(customer, "Rua de Teste, 123", items_data)

    assert Order.objects.count() == initial_orders
    assert OrderItem.objects.count() == initial_items
