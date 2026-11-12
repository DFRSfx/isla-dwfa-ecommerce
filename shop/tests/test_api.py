from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import (
    CategoryFactory,
    CustomerFactory,
    OrderFactory,
    OrderItemFactory,
    PaymentFactory,
    ProductFactory,
)
from shop.models import Order, OrderItem, OrderStatus, Payment, PaymentStatus


def client_for(user):
    """APIClient autenticado (Ficha 03 fechou a API) · authenticated client."""
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def gestor_client():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return client_for(gestor)


@pytest.mark.django_db
def test_product_list_is_paginated():
    """
    Test 1 (Lista):
    GET to product list endpoint returns 200, pagination envelope,
    and len(results) == PAGE_SIZE (20) with more than 20 rows created.
    """
    ProductFactory.create_batch(25)
    client = APIClient()

    response = client.get("/api/v1/products/")
    assert response.status_code == 200

    body = response.json()
    assert "count" in body
    assert "next" in body
    assert "previous" in body
    assert "results" in body
    assert body["count"] == 25
    assert len(body["results"]) == 20

    # Page 2 returns remaining 5 products
    response_page2 = client.get("/api/v1/products/?page=2")
    assert response_page2.status_code == 200
    assert len(response_page2.json()["results"]) == 5


@pytest.mark.django_db
def test_create_and_validate_order_item():
    """
    Test 2 (Criar e validar):
    Valid POST returns 201 and persists row.
    POST violating validate() rule (quantity > stock) returns 400 with field in errors.
    """
    client = gestor_client()
    order = OrderFactory()
    product = ProductFactory(stock=5, price="15.00")

    # 1. Valid POST
    valid_payload = {
        "order": order.id,
        "product": product.id,
        "quantity": 3,
    }
    response_valid = client.post("/api/v1/order-items/", valid_payload, format="json")
    assert response_valid.status_code == 201
    assert OrderItem.objects.filter(order=order, product=product, quantity=3).exists()

    # 2. Invalid POST violating validate() (quantity > stock)
    invalid_payload = {
        "order": OrderFactory().id,
        "product": product.id,
        "quantity": 10,  # 10 > 5 stock
    }
    response_invalid = client.post("/api/v1/order-items/", invalid_payload, format="json")
    assert response_invalid.status_code == 400
    errors = response_invalid.json()
    assert "quantity" in errors
    assert "stock" in errors["quantity"][0].lower()


@pytest.mark.django_db
def test_order_list_is_paginated_without_n_plus_one(django_assert_max_num_queries):
    """
    Test 3 (Sem N+1):
    Listing orders with nested items runs in <= 4 queries for 20 displayed rows
    (1 is_gestor group lookup + 1 count + 1 orders with customer JOIN
    + 1 prefetch items with product JOIN). Still constant, no N+1.
    """
    for order in OrderFactory.create_batch(25):
        OrderItemFactory.create_batch(3, order=order)

    client = gestor_client()
    with django_assert_max_num_queries(4):
        response = client.get("/api/v1/orders/")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 25 and len(body["results"]) == 20
    assert body["results"][0]["items"][0]["product_name"]


@pytest.mark.django_db
def test_nested_order_creation_atomic_rollback_on_invalid_item():
    """
    Optional challenge (ACABARAM CEDO):
    POST /api/v1/orders/ with nested items creates order and items atomically.
    An invalid item (quantity > stock) rolls back the whole transaction and leaves no order.
    """
    customer = CustomerFactory()
    client = client_for(customer.user)
    prod_ok = ProductFactory(stock=10, price="20.00")
    prod_fail = ProductFactory(stock=2, price="10.00")

    initial_orders = Order.objects.count()

    # 1. Invalid payload: second item requests 10 units but stock is 2
    invalid_payload = {
        "customer": customer.id,
        "shipping_address": "Rua Inválida, 999",
        "items": [
            {"product": prod_ok.id, "quantity": 2},
            {"product": prod_fail.id, "quantity": 10},
        ],
    }
    response_fail = client.post("/api/v1/orders/", invalid_payload, format="json")
    assert response_fail.status_code == 400
    assert Order.objects.count() == initial_orders

    # 2. Valid payload: both items within stock
    valid_payload = {
        "customer": customer.id,
        "shipping_address": "Rua Válida, 123",
        "items": [
            {"product": prod_ok.id, "quantity": 2},
            {"product": prod_fail.id, "quantity": 1},
        ],
    }
    response_ok = client.post("/api/v1/orders/", valid_payload, format="json")
    assert response_ok.status_code == 201
    assert Order.objects.count() == initial_orders + 1
    new_order = Order.objects.get(id=response_ok.json()["id"])
    assert new_order.items.count() == 2


@pytest.mark.django_db
def test_order_pay_action_transitions_status_and_returns_conflict_on_repeat():
    """
    Test non-CRUD action:
    POST /api/v1/orders/{id}/pay/ marks order as paid (200).
    A second attempt returns 409 Conflict.
    """
    order = OrderFactory(status=OrderStatus.PENDING)
    client = client_for(order.customer.user)
    OrderItemFactory.create_batch(2, order=order)

    # First pay call -> 200 OK
    response = client.post(f"/api/v1/orders/{order.id}/pay/")
    assert response.status_code == 200
    order.refresh_from_db()
    assert order.status == OrderStatus.PAID
    assert response.json()["status"] == OrderStatus.PAID

    # Repeated pay call -> 409 Conflict
    response_repeat = client.post(f"/api/v1/orders/{order.id}/pay/")
    assert response_repeat.status_code == 409


@pytest.mark.django_db
def test_order_pay_completes_existing_pending_payment():
    """
    Regression: the seed creates a pending Payment for pending orders.
    Paying such an order completes that Payment instead of creating a
    second one (Payment.order is OneToOne -> previously IntegrityError/500).
    """
    order = OrderFactory(status=OrderStatus.PENDING)
    client = client_for(order.customer.user)
    OrderItemFactory(order=order, quantity=2, unit_price="10.00")
    payment = PaymentFactory(order=order, amount="49.99", status=PaymentStatus.PENDING)

    response = client.post(f"/api/v1/orders/{order.id}/pay/")
    assert response.status_code == 200

    assert Payment.objects.filter(order=order).count() == 1
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.COMPLETED
    assert payment.amount == Decimal("20.00")


@pytest.mark.django_db
def test_nested_order_creation_decrements_stock():
    """
    Creating an order with nested items decrements each product's stock.
    """
    customer = CustomerFactory()
    client = client_for(customer.user)
    product = ProductFactory(stock=5, price="10.00")
    other = ProductFactory(stock=4, price="3.00")

    payload = {
        "customer": customer.id,
        "shipping_address": "Rua do Stock, 1",
        "items": [
            {"product": product.id, "quantity": 5},
            {"product": other.id, "quantity": 1},
        ],
    }
    response = client.post("/api/v1/orders/", payload, format="json")
    assert response.status_code == 201
    product.refresh_from_db()
    other.refresh_from_db()
    assert product.stock == 0
    assert other.stock == 3

    # Stock is exhausted: a further order is rejected and stock is untouched
    payload["items"] = [{"product": product.id, "quantity": 1}]
    response_fail = client.post("/api/v1/orders/", payload, format="json")
    assert response_fail.status_code == 400
    product.refresh_from_db()
    assert product.stock == 0


@pytest.mark.django_db
def test_product_filter_search_and_ordering():
    """
    Test filterset, search, and ordering on products:
    ?min_price=10&search=lamp&ordering=-price&page=1
    """
    client = APIClient()
    cat = CategoryFactory(name="Lighting", slug="lighting")
    ProductFactory(category=cat, name="Desk Lamp", price="25.00")
    ProductFactory(category=cat, name="Floor Lamp", price="55.00")
    ProductFactory(category=cat, name="Cheap Lamp", price="5.00")
    ProductFactory(category=cat, name="Office Chair", price="99.00")

    response = client.get("/api/v1/products/?min_price=10&search=Lamp&ordering=-price&page=1")
    assert response.status_code == 200
    data = response.json()

    # Only Floor Lamp ($55) and Desk Lamp ($25) match (name has 'Lamp' and price >= 10),
    # ordered descending by price
    names = [item["name"] for item in data["results"]]
    assert names == ["Floor Lamp", "Desk Lamp"]


@pytest.mark.django_db
def test_delete_pending_order_restores_stock_and_drops_pending_payment():
    """
    Regression: Payment.order is PROTECT, so deleting a seeded order (which always has a
    pending Payment) raised ProtectedError -> 500. Now the pending payment goes with it
    and the items' quantities go back to stock.
    """
    order = OrderFactory(status=OrderStatus.PENDING)
    product = ProductFactory(stock=7)
    OrderItemFactory(order=order, product=product, quantity=3)
    PaymentFactory(order=order, status=PaymentStatus.PENDING)

    response = client_for(order.customer.user).delete(f"/api/v1/orders/{order.id}/")
    assert response.status_code == 204
    assert not Order.objects.filter(pk=order.pk).exists()
    assert not Payment.objects.filter(order_id=order.pk).exists()
    product.refresh_from_db()
    assert product.stock == 10


@pytest.mark.django_db
def test_delete_paid_order_is_409():
    order = OrderFactory(status=OrderStatus.PAID)
    PaymentFactory(order=order, status=PaymentStatus.COMPLETED)

    response = client_for(order.customer.user).delete(f"/api/v1/orders/{order.id}/")
    assert response.status_code == 409
    assert Order.objects.filter(pk=order.pk).exists()


@pytest.mark.django_db
def test_patch_order_items_is_400_not_500():
    """Regression: writable nested items on update hit DRF's AssertionError -> 500."""
    order = OrderFactory()
    product = ProductFactory()
    response = client_for(order.customer.user).patch(
        f"/api/v1/orders/{order.id}/",
        {"items": [{"product": product.id, "quantity": 1}]},
        format="json",
    )
    assert response.status_code == 400
    assert "items" in response.json()


@pytest.mark.django_db
def test_nested_order_with_repeated_product_is_400_not_500():
    """Regression: a repeated product violated UniqueConstraint(order, product) -> 500."""
    customer = CustomerFactory()
    product = ProductFactory(stock=10)
    payload = {
        "shipping_address": "Rua Repetida, 1",
        "items": [
            {"product": product.id, "quantity": 1},
            {"product": product.id, "quantity": 2},
        ],
    }
    response = client_for(customer.user).post("/api/v1/orders/", payload, format="json")
    assert response.status_code == 400
    assert "items" in response.json()
    product.refresh_from_db()
    assert product.stock == 10


@pytest.mark.django_db
def test_product_filter_in_stock():
    """?in_stock=true hides sold-out products; ?in_stock=false shows only them."""
    client = APIClient()
    ProductFactory(name="Available Tee", stock=3)
    ProductFactory(name="Sold Out Tee", stock=0)

    names = [p["name"] for p in client.get("/api/v1/products/?in_stock=true").json()["results"]]
    assert "Available Tee" in names
    assert "Sold Out Tee" not in names

    names = [p["name"] for p in client.get("/api/v1/products/?in_stock=false").json()["results"]]
    assert names == ["Sold Out Tee"]


@pytest.mark.django_db
def test_category_list_includes_product_count():
    """Categories carry product_count so the catalogue filter needs one request, not N+1."""
    client = APIClient()
    tees = CategoryFactory(name="Tees", slug="tees")
    CategoryFactory(name="Empty", slug="empty")
    ProductFactory.create_batch(3, category=tees)

    results = client.get("/api/v1/categories/").json()["results"]
    counts = {c["slug"]: c["product_count"] for c in results}
    assert counts["tees"] == 3
    assert counts["empty"] == 0


@pytest.mark.django_db
def test_paying_an_order_stamps_paid_at():
    """POST /pay/ records when the order was paid; it is exposed read-only in the API."""
    order = OrderFactory(status=OrderStatus.PENDING)
    OrderItemFactory(order=order)
    assert order.paid_at is None

    response = client_for(order.customer.user).post(f"/api/v1/orders/{order.pk}/pay/")
    assert response.status_code == 200
    assert response.json()["paid_at"] is not None
    order.refresh_from_db()
    assert order.paid_at is not None
    assert order.shipped_at is None


@pytest.mark.django_db
def test_gestor_shipping_stamps_shipped_at_and_estimates_delivery():
    """Changing status to shipped stamps shipped_at and returns an estimated delivery date."""
    order = OrderFactory(status=OrderStatus.PAID)
    paid_at = order.paid_at
    assert paid_at is not None

    response = gestor_client().patch(
        f"/api/v1/orders/{order.pk}/", {"status": "shipped"}, format="json"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["shipped_at"] is not None
    assert body["estimated_delivery"] is not None

    order.refresh_from_db()
    assert order.paid_at == paid_at  # earlier timestamps are never overwritten


@pytest.mark.django_db
def test_status_timestamps_are_read_only_for_gestores():
    """Timestamps are stamped by the model; a gestor cannot write them directly."""
    order = OrderFactory(status=OrderStatus.PENDING)
    gestor_client().patch(
        f"/api/v1/orders/{order.pk}/",
        {"paid_at": "2020-01-01T00:00:00Z", "shipped_at": "2020-01-01T00:00:00Z"},
        format="json",
    )
    order.refresh_from_db()
    assert order.paid_at is None
    assert order.shipped_at is None


@pytest.mark.django_db
def test_cancelling_stamps_cancelled_at():
    order = OrderFactory(status=OrderStatus.PENDING)
    order.status = OrderStatus.CANCELLED
    order.save(update_fields=["status"])
    order.refresh_from_db()
    assert order.cancelled_at is not None


def test_add_business_days_skips_weekends():
    from datetime import date

    from shop.serializers import add_business_days

    friday = date(2026, 11, 13)
    assert add_business_days(friday, 2) == date(2026, 11, 17)  # Mon 16 + Tue 17
