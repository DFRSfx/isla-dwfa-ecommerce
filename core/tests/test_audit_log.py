from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from core.models import AuditLog
from shop.factories import CouponFactory, CustomerFactory, OrderFactory, OrderItemFactory
from shop.models import OrderStatus
from shop.services import delete_order, pay_order


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def gestor_client():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return client_for(gestor)


@pytest.mark.django_db
def test_audit_logs_endpoint_rbac():
    """Valida o controlo de acessos ao endpoint /api/v1/audit-logs/:
    - Anónimo -> 401
    - Cliente normal -> 403
    - Gestor -> 200
    """
    AuditLog.objects.create(
        action="system.startup",
        resource_type="System",
        resource_id="0",
    )

    # 1. Anónimo -> 401
    anon = APIClient()
    assert anon.get("/api/v1/audit-logs/").status_code == 401

    # 2. Cliente normal -> 403
    customer = CustomerFactory()
    cust_client = client_for(customer.user)
    assert cust_client.get("/api/v1/audit-logs/").status_code == 403

    # 3. Gestor -> 200
    g_client = gestor_client()
    resp = g_client.get("/api/v1/audit-logs/")
    assert resp.status_code == 200
    assert resp.json()["count"] >= 1


@pytest.mark.django_db
def test_pay_order_creates_audit_log():
    """Valida que o pagamento de uma encomenda gera registo de auditoria imutável."""
    order = OrderFactory(status=OrderStatus.PENDING)
    OrderItemFactory(order=order, quantity=2, unit_price="10.00")

    pay_order(order)

    log = AuditLog.objects.filter(
        action="order.paid",
        resource_type="Order",
        resource_id=str(order.pk),
    ).first()

    assert log is not None
    assert log.user == order.customer.user
    assert "total" in log.details
    assert log.details["total"] == "20.00"


@pytest.mark.django_db
def test_delete_order_creates_audit_log():
    """Valida que a eliminação de uma encomenda gera registo de auditoria."""
    order = OrderFactory(status=OrderStatus.PENDING)
    OrderItemFactory(order=order, quantity=1, unit_price="15.00")
    order_id = order.pk
    customer_user = order.customer.user

    delete_order(order)

    log = AuditLog.objects.filter(
        action="order.deleted",
        resource_type="Order",
        resource_id=str(order_id),
    ).first()

    assert log is not None
    assert log.user == customer_user


@pytest.mark.django_db
def test_coupon_validation_creates_audit_log():
    """Valida que a consulta e validação de cupões por um cliente gera audit log."""
    now = timezone.now()
    CouponFactory(
        code="DESCONTO15",
        discount_percent=15,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=5),
        is_active=True,
    )
    customer = CustomerFactory()
    client = client_for(customer.user)

    resp = client.post("/api/v1/coupons/validate/", {"code": "desconto15"})
    assert resp.status_code == 200

    log = AuditLog.objects.filter(
        action="coupon.validated",
        resource_type="Coupon",
        resource_id="DESCONTO15",
    ).first()

    assert log is not None
    assert log.user == customer.user
    assert log.details["discount_percent"] == 15
