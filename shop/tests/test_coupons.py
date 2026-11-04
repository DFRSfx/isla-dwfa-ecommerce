from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import CouponFactory, CustomerFactory
from shop.models import Coupon


def client_for(user):
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def gestor_client():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return client_for(gestor)


@pytest.mark.django_db
def test_coupon_list_by_role():
    """
    Test 1 (Lista e Autorização por Papel):
    - Anónimo -> 401.
    - Cliente normal -> 403 (cupões são geridos internamente pela loja).
    - Gestor -> 200 com lista completa e paginação.
    """
    CouponFactory.create_batch(3)

    # 1. Anónimo
    client = APIClient()
    assert client.get("/api/v1/coupons/").status_code == 401

    # 2. Cliente normal
    customer = CustomerFactory.create()
    cust_client = client_for(customer.user)
    assert cust_client.get("/api/v1/coupons/").status_code == 403

    # 3. Gestor
    g_client = gestor_client()
    resp = g_client.get("/api/v1/coupons/")
    assert resp.status_code == 200
    assert resp.json()["count"] == 3


@pytest.mark.django_db
def test_gestor_can_create_coupon_and_normalizes_code():
    """
    Test 2 (Criação):
    - Gestor cria cupão com código em minúsculas -> 201 com código em UPPERCASE.
    - Cliente normal a tentar criar cupão -> 403.
    """
    now = timezone.now()
    payload = {
        "code": "natal2026",
        "discount_percent": 25,
        "valid_from": now.isoformat(),
        "valid_to": (now + timedelta(days=15)).isoformat(),
        "max_uses": 50,
        "is_active": True,
    }

    # Cliente normal -> 403
    customer = CustomerFactory.create()
    assert client_for(customer.user).post("/api/v1/coupons/", payload).status_code == 403

    # Gestor -> 201
    g_client = gestor_client()
    resp = g_client.post("/api/v1/coupons/", payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["code"] == "NATAL2026"
    assert data["discount_percent"] == 25
    assert Coupon.objects.filter(code="NATAL2026").exists()


@pytest.mark.django_db
def test_coupon_business_rules_validation():
    """
    Test 3 (Regras de Negócio e Validações):
    - Desconto tem de estar entre 1 e 100%.
    - valid_to não pode ser anterior ou igual a valid_from.
    """
    now = timezone.now()
    g_client = gestor_client()

    # Desconto 0% ou >100% -> 400
    resp_zero = g_client.post(
        "/api/v1/coupons/",
        {
            "code": "ZERO",
            "discount_percent": 0,
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=1)).isoformat(),
        },
    )
    assert resp_zero.status_code == 400

    resp_150 = g_client.post(
        "/api/v1/coupons/",
        {
            "code": "TOO_MUCH",
            "discount_percent": 150,
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=1)).isoformat(),
        },
    )
    assert resp_150.status_code == 400

    # Data fim anterior à data início -> 400
    resp_dates = g_client.post(
        "/api/v1/coupons/",
        {
            "code": "INVALID_DATES",
            "discount_percent": 10,
            "valid_from": now.isoformat(),
            "valid_to": (now - timedelta(days=2)).isoformat(),
        },
    )
    assert resp_dates.status_code == 400


@pytest.mark.django_db
def test_coupon_validate_action_and_lifecycle():
    """
    Test 4 (Ação Customizada e Ciclo de Vida):
    POST /api/v1/coupons/validate/ permite a clientes autenticados verificar se um cupão é válido.
    - Cupão ativo e em prazo -> 200 {"valid": True, ...}.
    - Cupão expirado, inativo ou com limite atingido -> 400 com mensagem apropriada.
    """
    now = timezone.now()
    customer = CustomerFactory.create()
    client = client_for(customer.user)

    # 1. Cupão Válido
    CouponFactory.create(
        code="PROMO20",
        discount_percent=20,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=10),
        max_uses=10,
        times_used=2,
        is_active=True,
    )
    resp_valid = client.post("/api/v1/coupons/validate/", {"code": "promo20"})
    assert resp_valid.status_code == 200
    assert resp_valid.json()["valid"] is True
    assert resp_valid.json()["discount_percent"] == 20

    # 2. Cupão Inativo
    inactive_coupon = CouponFactory.create(
        code="DESATIVADO",
        is_active=False,
    )
    resp_inactive = client.post("/api/v1/coupons/validate/", {"code": inactive_coupon.code})
    assert resp_inactive.status_code == 400
    assert "inactive" in str(resp_inactive.json())

    # 3. Cupão Expirado
    expired_coupon = CouponFactory.create(
        code="EXPIRADO",
        valid_from=now - timedelta(days=20),
        valid_to=now - timedelta(days=1),
    )
    resp_exp = client.post("/api/v1/coupons/validate/", {"code": expired_coupon.code})
    assert resp_exp.status_code == 400
    assert "expired" in str(resp_exp.json())

    # 4. Cupão Esgotado (limite de utilizações atingido)
    exhausted_coupon = CouponFactory.create(
        code="ESGOTADO",
        max_uses=5,
        times_used=5,
    )
    resp_exh = client.post("/api/v1/coupons/validate/", {"code": exhausted_coupon.code})
    assert resp_exh.status_code == 400
    assert "limit" in str(resp_exh.json())
