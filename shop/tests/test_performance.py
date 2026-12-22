"""Testes de performance (contagem de queries) e observabilidade (Ficha 06 · Passo 6 e Parte 3)."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.db import transaction
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from core.metrics import ORDERS_PAID
from shop.factories import (
    CouponFactory,
    CustomerFactory,
    OrderFactory,
    OrderItemFactory,
    ProductFactory,
)
from shop.models import OrderStatus

pytestmark = pytest.mark.django_db


def _gestor_client() -> APIClient:
    user = UserFactory()
    user.groups.add(Group.objects.get(name="gestores"))
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def _make_orders(n: int) -> None:
    customer = CustomerFactory()
    coupon = CouponFactory()
    products = ProductFactory.create_batch(2, price=Decimal("25.00"), stock=100)
    for idx in range(n):
        order = OrderFactory(
            customer=customer,
            coupon=coupon if idx % 2 == 0 else None,
            status=OrderStatus.PENDING,
        )
        for product in products:
            OrderItemFactory(order=order, product=product, quantity=1, unit_price=product.price)


def test_order_list_query_count_does_not_grow(django_assert_num_queries):
    """Passo 6 (Dário): GET /api/v1/orders/ faz o mesmo nº de queries com 5 e com 20 encomendas.

    Garante que `select_related("customer__user", "coupon")`, `prefetch_related("items__product")`
    e a subquery correlacionada de `total` impedem qualquer regressão para N+1.
    """
    api = _gestor_client()
    _make_orders(5)

    # Aquece (carrega grupo gestores / caches internas)
    warm = api.get("/api/v1/orders/")
    assert warm.status_code == 200

    # Com 5 encomendas (com cupões e 2 linhas cada), após cache de is_gestor:
    # 1. COUNT(*) paginação
    # 2. SELECT orders + customer + user + coupon + subquery total (LIMIT 20)
    # 3. SELECT orderitems + product (prefetch_related)
    with django_assert_num_queries(3):
        resp_5 = api.get("/api/v1/orders/")
    assert resp_5.status_code == 200
    assert len(resp_5.json()["results"]) == 5

    # Acrescenta +15 encomendas (total = 20, página cheia): o nº de queries mantém-se em 3.
    _make_orders(15)
    with django_assert_num_queries(3):
        resp_20 = api.get("/api/v1/orders/")
    assert resp_20.status_code == 200
    assert len(resp_20.json()["results"]) == 20


def test_order_pending_filter_query_count_does_not_grow(django_assert_num_queries):
    """Passo 6 (Dinis): GET /api/v1/orders/?status=pending mantém 3 queries com 5 e 20 linhas."""
    api = _gestor_client()
    _make_orders(5)
    customer = CustomerFactory()
    OrderFactory(customer=customer, status=OrderStatus.PAID)
    OrderFactory(customer=customer, status=OrderStatus.CANCELLED)

    # Aquece (carrega grupo gestores / caches internas)
    warm = api.get("/api/v1/orders/?status=pending")
    assert warm.status_code == 200

    with django_assert_num_queries(3):
        resp_5 = api.get("/api/v1/orders/?status=pending")
    assert resp_5.status_code == 200
    assert len(resp_5.json()["results"]) == 5

    _make_orders(15)
    with django_assert_num_queries(3):
        resp_20 = api.get("/api/v1/orders/?status=pending")
    assert resp_20.status_code == 200
    assert len(resp_20.json()["results"]) == 20


def test_server_timing_header_and_metrics_endpoint():
    """Passo 1 + Parte 3 (Opção A): Server-Timing em cada pedido e /metrics acessível."""
    api = APIClient()
    resp = api.get("/api/v1/products/")
    assert resp.status_code == 200
    assert "Server-Timing" in resp
    assert "app;dur=" in resp["Server-Timing"]
    assert "db;dur=" in resp["Server-Timing"]
    assert "X-Request-ID" in resp

    metrics_resp = api.get("/metrics")
    assert metrics_resp.status_code == 200
    body = metrics_resp.content.decode()
    assert "shop_request_db_queries" in body
    assert "shop_orders_paid_total" in body


def test_orders_paid_counter_increments_only_after_commit(django_capture_on_commit_callbacks):
    """Parte 3 (Opção A): o Counter shop_orders_paid_total só sobe depois do commit."""
    customer = CustomerFactory()
    product = ProductFactory(price=Decimal("40.00"), stock=10)
    order = OrderFactory(customer=customer, coupon=None, status=OrderStatus.PENDING)
    OrderItemFactory(order=order, product=product, quantity=1, unit_price=product.price)

    api = APIClient()
    api.force_authenticate(user=customer.user)

    before = ORDERS_PAID.labels(has_coupon="false")._value.get()
    with django_capture_on_commit_callbacks(execute=True):
        resp = api.post(f"/api/v1/orders/{order.pk}/pay/")
    assert resp.status_code == 200
    after = ORDERS_PAID.labels(has_coupon="false")._value.get()
    assert after == before + 1

    # Segunda tentativa (409 Conflict) não incrementa o contador
    with django_capture_on_commit_callbacks(execute=True):
        resp_again = api.post(f"/api/v1/orders/{order.pk}/pay/")
    assert resp_again.status_code == 409
    assert ORDERS_PAID.labels(has_coupon="false")._value.get() == after

    # Garante que dentro de uma transação revertida o on_commit não dispara
    order_rollback = OrderFactory(customer=customer, coupon=None, status=OrderStatus.PENDING)
    OrderItemFactory(order=order_rollback, product=product, quantity=1, unit_price=product.price)

    before_rollback = ORDERS_PAID.labels(has_coupon="false")._value.get()
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError, match="forced rollback"):
            with transaction.atomic():
                pay_resp = api.post(f"/api/v1/orders/{order_rollback.pk}/pay/")
                assert pay_resp.status_code == 200
                raise RuntimeError("forced rollback")
    assert ORDERS_PAID.labels(has_coupon="false")._value.get() == before_rollback


def test_request_log_captures_jwt_user_id_and_sanitizes_request_id(caplog):
    """Logs estruturados capturam user_id em pedidos JWT e sanitizam X-Request-ID."""
    import logging

    from rest_framework_simplejwt.tokens import RefreshToken

    user = UserFactory()
    access = str(RefreshToken.for_user(user).access_token)
    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    with caplog.at_level(logging.INFO, logger="core.request"):
        resp = api.get("/api/v1/me/", HTTP_X_REQUEST_ID="bad value\r\nwith spaces!")
    assert resp.status_code == 200
    assert "bad value" not in resp["X-Request-ID"]
    assert len(resp["X-Request-ID"]) == 12

    records = [r for r in caplog.records if r.name == "core.request" and r.view == "me"]
    assert records
    assert records[-1].user_id == user.pk
