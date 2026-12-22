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


@pytest.mark.django_db
def test_coupon_applied_to_order_and_consumed_on_payment():
    """
    Test 5 (Consumo Real de Cupão e Desconto em Encomenda):
    - Cupão associado à encomenda via Order.coupon.
    - Ao pagar a encomenda (POST /orders/{id}/pay/), o desconto é aplicado
      no montante do Payment e times_used do Coupon é incrementado atomicamente.
    """
    from decimal import Decimal

    from shop.factories import OrderFactory, OrderItemFactory, ProductFactory
    from shop.models import Payment

    now = timezone.now()
    customer = CustomerFactory.create()
    client = client_for(customer.user)

    coupon = CouponFactory.create(
        code="DESCONTO20",
        discount_percent=20,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=10),
        max_uses=10,
        times_used=0,
        is_active=True,
    )

    product = ProductFactory.create(price=Decimal("50.00"), stock=10)
    order = OrderFactory.create(customer=customer, coupon=coupon)
    OrderItemFactory.create(order=order, product=product, quantity=2, unit_price=product.price)
    # Subtotal: 2 * 50 = 100.00. Com 20% desconto: 80.00

    resp_pay = client.post(f"/api/v1/orders/{order.id}/pay/")
    assert resp_pay.status_code == 200

    order.refresh_from_db()
    coupon.refresh_from_db()

    # 1. times_used incrementado de 0 para 1
    assert coupon.times_used == 1

    # 2. Pagamento reflete o valor com desconto
    payment = Payment.objects.get(order=order)
    assert payment.amount == Decimal("80.00")
    assert payment.metadata["discount"] == "20.00"
    assert payment.metadata["coupon"] == "DESCONTO20"

    # 3. GET /api/v1/orders/{id}/ devolve o total já com desconto aplicado (não o subtotal)
    order_resp = client.get(f"/api/v1/orders/{order.id}/")
    assert order_resp.status_code == 200
    assert Decimal(order_resp.json()["total"]) == Decimal("80.00")


@pytest.mark.django_db
def test_coupon_rule_once_per_customer_and_object_permission():
    """
    Test 6 (Regra Uma Vez Por Cliente e Permissão Por Objeto):
    - Cliente não pode reutilizar o mesmo cupão numa segunda encomenda.
    - Permissão por objeto: cliente pode ler detalhe do cupão válido (GET /coupons/{id}/),
      mas não pode editar nem apagar (PATCH / DELETE -> 403).
    """
    now = timezone.now()
    customer = CustomerFactory.create()
    client = client_for(customer.user)

    coupon = CouponFactory.create(
        code="UNICO",
        discount_percent=15,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=5),
        max_uses=100,
        times_used=0,
        is_active=True,
    )

    # 1. Validação inicial bem sucedida
    resp1 = client.post("/api/v1/coupons/validate/", {"code": "UNICO"})
    assert resp1.status_code == 200

    # 2. Cria encomenda associando o cupão
    from shop.factories import OrderFactory

    OrderFactory.create(customer=customer, coupon=coupon)

    # 3. Segunda tentativa de validação falha com regra 'uma vez por cliente'
    resp2 = client.post("/api/v1/coupons/validate/", {"code": "UNICO"})
    assert resp2.status_code == 400
    assert "já foi utilizado" in str(resp2.json())

    # 4. Regra por objeto: cliente pode ler GET /coupons/{id}/
    resp_get = client.get(f"/api/v1/coupons/{coupon.id}/")
    assert resp_get.status_code == 200
    assert resp_get.json()["code"] == "UNICO"

    # 5. Cliente não pode editar nem apagar -> 403
    assert (
        client.patch(f"/api/v1/coupons/{coupon.id}/", {"discount_percent": 50}).status_code == 403
    )
    assert client.delete(f"/api/v1/coupons/{coupon.id}/").status_code == 403


@pytest.mark.django_db
def test_duplicate_code_ignores_case_and_is_400_not_500():
    """O código é guardado em maiúsculas: 'promo20' colide com 'PROMO20' → 400 no campo."""
    CouponFactory(code="PROMO20")
    api = gestor_client()
    now = timezone.now()

    response = api.post(
        "/api/v1/coupons/",
        {
            "code": "  promo20 ",
            "discount_percent": 10,
            "valid_from": now.isoformat(),
            "valid_to": (now + timedelta(days=5)).isoformat(),
        },
        format="json",
    )

    assert response.status_code == 400
    assert "code" in response.data
    assert Coupon.objects.filter(code__iexact="promo20").count() == 1


@pytest.mark.django_db
def test_issued_coupon_code_and_percentage_are_immutable():
    """Um cupão já emitido não muda de código nem de percentagem (contorno da regra)."""
    coupon = CouponFactory(code="FIXO10", discount_percent=10)
    api = gestor_client()

    changed_code = api.patch(f"/api/v1/coupons/{coupon.pk}/", {"code": "OUTRO"}, format="json")
    changed_pct = api.patch(
        f"/api/v1/coupons/{coupon.pk}/", {"discount_percent": 90}, format="json"
    )

    assert changed_code.status_code == 400 and "code" in changed_code.data
    assert changed_pct.status_code == 400 and "discount_percent" in changed_pct.data
    coupon.refresh_from_db()
    assert (coupon.code, coupon.discount_percent) == ("FIXO10", 10)


@pytest.mark.django_db
def test_featured_coupon_is_single_and_public_endpoint_reflects_it():
    """Só 1 cupão pode estar em destaque; GET /coupons/featured/ é público (200 ou 204)."""
    anon = APIClient()
    gestor = gestor_client()
    now = timezone.now()

    c1 = CouponFactory(
        code="PRIMEIRO",
        discount_percent=10,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=10),
        is_active=True,
    )
    c2 = CouponFactory(
        code="SEGUNDO",
        discount_percent=25,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=10),
        is_active=True,
    )

    # Sem destaque → 204
    assert anon.get("/api/v1/coupons/featured/").status_code == 204

    # Destacar c1 → anónimo vê PRIMEIRO
    resp1 = gestor.patch(f"/api/v1/coupons/{c1.pk}/", {"is_featured": True}, format="json")
    assert resp1.status_code == 200
    assert resp1.json()["is_featured"] is True

    pub1 = anon.get("/api/v1/coupons/featured/")
    assert pub1.status_code == 200
    assert pub1.json() == {"code": "PRIMEIRO", "discount_percent": 10}

    # Destacar c2 → remove destaque de c1 atomicamente (só 1 destacado)
    resp2 = gestor.patch(f"/api/v1/coupons/{c2.pk}/", {"is_featured": True}, format="json")
    assert resp2.status_code == 200
    c1.refresh_from_db()
    c2.refresh_from_db()
    assert c1.is_featured is False
    assert c2.is_featured is True

    pub2 = anon.get("/api/v1/coupons/featured/")
    assert pub2.status_code == 200
    assert pub2.json() == {"code": "SEGUNDO", "discount_percent": 25}

    # Desativar c2 limpa is_featured automaticamente e o endpoint volta a 204
    resp_off = gestor.patch(f"/api/v1/coupons/{c2.pk}/", {"is_active": False}, format="json")
    assert resp_off.status_code == 200
    assert resp_off.json()["is_featured"] is False
    assert anon.get("/api/v1/coupons/featured/").status_code == 204


@pytest.mark.django_db
def test_cannot_feature_inactive_or_expired_coupon():
    """Tentar destacar um cupão inativo ou expirado devolve 400 RFC 9457 em is_featured."""
    gestor = gestor_client()
    now = timezone.now()

    inactive = CouponFactory(
        code="OFF10",
        is_active=False,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=10),
    )
    expired = CouponFactory(
        code="OLD10",
        is_active=True,
        valid_from=now - timedelta(days=10),
        valid_to=now - timedelta(days=1),
    )

    r_inactive = gestor.patch(
        f"/api/v1/coupons/{inactive.pk}/", {"is_featured": True}, format="json"
    )
    r_expired = gestor.patch(f"/api/v1/coupons/{expired.pk}/", {"is_featured": True}, format="json")
    assert r_inactive.status_code == 400 and "is_featured" in r_inactive.data
    assert r_expired.status_code == 400 and "is_featured" in r_expired.data


@pytest.mark.django_db
def test_gestor_can_still_deactivate_or_extend_an_issued_coupon():
    coupon = CouponFactory(code="FIXO10", discount_percent=10, is_active=True)
    api = gestor_client()

    response = api.patch(
        f"/api/v1/coupons/{coupon.pk}/",
        {"is_active": False, "code": "fixo10", "discount_percent": 10},
        format="json",
    )

    assert response.status_code == 200
    coupon.refresh_from_db()
    assert coupon.is_active is False


@pytest.mark.django_db
def test_customer_cannot_enumerate_unused_coupon_by_id():
    """1ª camada anti-IDOR: cliente que não usou o cupão recebe 404 (não 200 nem 403)."""
    customer = CustomerFactory.create()
    unused_coupon = CouponFactory.create(code="SECRETO50", discount_percent=50, is_active=True)

    resp = client_for(customer.user).get(f"/api/v1/coupons/{unused_coupon.pk}/")
    assert resp.status_code == 404


@pytest.mark.django_db
def test_pay_order_with_exhausted_coupon_returns_409_not_500():
    """Se o cupão esgotar antes do pagamento, pay_order devolve 409 Conflict (não 500)."""
    from decimal import Decimal

    from shop.factories import OrderFactory, OrderItemFactory, ProductFactory

    customer = CustomerFactory.create()
    coupon = CouponFactory.create(code="ULTIMO1", max_uses=1, times_used=1, is_active=True)
    product = ProductFactory.create(price=Decimal("30.00"), stock=5)
    order = OrderFactory.create(customer=customer, coupon=coupon)
    OrderItemFactory.create(order=order, product=product, quantity=1, unit_price=product.price)

    resp = client_for(customer.user).post(f"/api/v1/orders/{order.pk}/pay/")
    assert resp.status_code == 409
    coupon.refresh_from_db()
    assert coupon.times_used == 1
