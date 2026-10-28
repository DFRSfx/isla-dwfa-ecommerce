import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import CategoryFactory, CustomerFactory, OrderFactory, ProductFactory
from shop.models import OrderStatus

# --- Parte 1: JWT (login, refresh, /me/) -------------------------------------------------


def login(username, password="pass1234"):
    return APIClient().post(
        "/api/v1/auth/token/", {"username": username, "password": password}, format="json"
    )


@pytest.mark.django_db
def test_orders_without_token_is_401():
    assert APIClient().get("/api/v1/orders/").status_code == 401


@pytest.mark.django_db
def test_login_returns_access_and_refresh():
    user = UserFactory()
    r = login(user.username)
    assert r.status_code == 200
    assert {"access", "refresh"} <= r.json().keys()


@pytest.mark.django_db
def test_refresh_rotates_and_blacklists_the_old_token():
    tokens = login(UserFactory().username).json()
    api = APIClient()

    first = api.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert first.status_code == 200
    assert "refresh" in first.json()  # ROTATE_REFRESH_TOKENS

    again = api.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert again.status_code == 401
    assert "blacklisted" in str(again.json()).lower()


@pytest.mark.django_db
def test_me_with_bearer_returns_identity_and_groups():
    user = UserFactory()
    user.groups.add(Group.objects.get(name="gestores"))
    access = login(user.username).json()["access"]

    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    r = api.get("/api/v1/me/")
    assert r.status_code == 200
    assert r.json() == {"id": user.id, "username": user.username, "groups": ["gestores"]}


@pytest.mark.django_db
def test_login_is_throttled_after_10_attempts_per_minute():
    responses = [login("ninguem", "errada") for _ in range(11)]
    assert [r.status_code for r in responses] == [401] * 10 + [429]
    assert "Retry-After" in responses[-1].headers


@pytest.mark.parametrize(
    "origin,allowed", [("http://localhost:5173", True), ("https://evil.example", False)]
)
def test_cors_preflight_only_allows_the_spa_origin(client, origin, allowed):
    r = client.options(
        "/api/v1/orders/",
        HTTP_ORIGIN=origin,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
    )
    assert r.status_code == 200
    assert (r.headers.get("Access-Control-Allow-Origin") == origin) is allowed


# --- Parte 4: matriz endpoint × papel ----------------------------------------------------
# Um teste por linha da matriz em docs/decisions.md (Ficha 03, Parte 2), pela mesma ordem.


@pytest.fixture
def actors(db):
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return {"anon": None, "customer": UserFactory(), "gestor": gestor}


def as_(user):
    api = APIClient()
    if user:
        api.force_authenticate(user=user)
    return api


def own_order(actors, **kwargs):
    """Encomenda do ator "customer" · an order owned by the "customer" actor."""
    return OrderFactory(customer=CustomerFactory(user=actors["customer"]), **kwargs)


# 1. GET /categories/, /products/ — ✓ ✓ ✓
@pytest.mark.parametrize("path", ["/api/v1/products/", "/api/v1/categories/"])
@pytest.mark.parametrize("role", ["anon", "customer", "gestor"])
def test_catalog_reads_are_public(actors, role, path):
    ProductFactory()
    assert as_(actors[role]).get(path).status_code == 200


# 2. POST/PATCH/DELETE /products/ — 401 · 403 · ✓
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 403), ("gestor", 201)])
def test_create_product_by_role(actors, role, expected):
    # O corpo do enunciado, tal e qual: slug e sku são gerados pelo servidor
    # The handout's body as-is: slug and sku are generated server-side
    body = {"name": "Lamp", "price": "9.90", "stock": 3, "category": CategoryFactory().id}
    r = as_(actors[role]).post("/api/v1/products/", body)
    assert r.status_code == expected
    if expected == 201:
        assert r.json()["slug"] == "lamp" and r.json()["sku"].startswith("SKU-")


@pytest.mark.parametrize("method,ok", [("patch", 200), ("delete", 204)], ids=["patch", "delete"])
@pytest.mark.parametrize("role", ["anon", "customer", "gestor"])
def test_change_product_by_role(actors, role, method, ok):
    product = ProductFactory()
    r = getattr(as_(actors[role]), method)(f"/api/v1/products/{product.id}/", {"stock": 10})
    assert r.status_code == {"anon": 401, "customer": 403, "gestor": ok}[role]


# 3. GET /orders/ — 401 · só as suas · todas
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", "own"), ("gestor", "all")])
def test_list_orders_by_role(actors, role, expected):
    own = own_order(actors)
    OrderFactory.create_batch(2)  # encomendas de outros clientes · other customers' orders

    r = as_(actors[role]).get("/api/v1/orders/")
    if expected == 401:
        assert r.status_code == 401
        return
    assert r.status_code == 200
    ids = {o["id"] for o in r.json()["results"]}
    if expected == "own":
        assert ids == {own.id}
    else:
        assert own.id in ids and len(ids) == 3


# 4. GET /orders/{id}/ de outro — 401 · 404 · ✓
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 404), ("gestor", 200)])
def test_get_other_customers_order_by_role(actors, role, expected):
    other = OrderFactory()
    assert as_(actors[role]).get(f"/api/v1/orders/{other.id}/").status_code == expected


@pytest.mark.parametrize(
    "method,suffix", [("get", ""), ("patch", ""), ("delete", ""), ("post", "pay/")]
)
def test_other_customers_order_is_404_for_every_method(actors, method, suffix):
    """Não se confirma que a encomenda existe · we don't confirm the order exists."""
    other = OrderFactory(status=OrderStatus.PENDING)
    r = getattr(as_(actors["customer"]), method)(f"/api/v1/orders/{other.id}/{suffix}")
    assert r.status_code == 404
    other.refresh_from_db()
    assert other.status == OrderStatus.PENDING


# 5. POST /orders/ — 401 · ✓ dono = eu · ✓
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 201), ("gestor", 201)])
def test_create_order_by_role_owner_is_me(actors, role, expected):
    victim = CustomerFactory()  # o corpo tenta pôr a encomenda em nome de outro
    body = {
        "customer": victim.id,
        "shipping_address": "Rua X, 1",
        "items": [{"product": ProductFactory(stock=5).id, "quantity": 1}],
    }
    r = as_(actors[role]).post("/api/v1/orders/", body, format="json")
    assert r.status_code == expected
    if expected == 201:
        assert r.json()["customer_username"] == actors[role].username
    assert victim.orders.count() == 0


# 6. PATCH /orders/{id}/ — 401 · sua, não o status · ✓ (gestor muda o status)
@pytest.mark.parametrize(
    "role,expected,status_after",
    [
        ("anon", 401, OrderStatus.PENDING),
        ("customer", 200, OrderStatus.PENDING),  # read_only_fields: ignorado
        ("gestor", 200, OrderStatus.SHIPPED),  # GestorOrderSerializer
    ],
)
def test_patch_order_status_by_role(actors, role, expected, status_after):
    order = own_order(actors, status=OrderStatus.PENDING)
    r = as_(actors[role]).patch(
        f"/api/v1/orders/{order.id}/",
        {"status": OrderStatus.SHIPPED, "shipping_address": "Rua Nova, 2"},
        format="json",
    )
    assert r.status_code == expected
    order.refresh_from_db()
    assert order.status == status_after


# 7. POST /orders/{id}/pay/ — 401 · só a sua · ✓
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 200), ("gestor", 200)])
def test_pay_own_order_by_role(actors, role, expected):
    order = own_order(actors, status=OrderStatus.PENDING)
    assert as_(actors[role]).post(f"/api/v1/orders/{order.id}/pay/").status_code == expected


# 8. GET /customers/ (e /payments/, /order-items/) — 401 · 403 · ✓
@pytest.mark.parametrize(
    "path", ["/api/v1/customers/", "/api/v1/payments/", "/api/v1/order-items/"]
)
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 403), ("gestor", 200)])
def test_backoffice_endpoints_are_gestor_only(actors, role, expected, path):
    assert as_(actors[role]).get(path).status_code == expected


# 9. GET /me/ — 401 · ✓ · ✓
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 200), ("gestor", 200)])
def test_me_by_role(actors, role, expected):
    r = as_(actors[role]).get("/api/v1/me/")
    assert r.status_code == expected
    if expected == 200:
        assert r.json()["username"] == actors[role].username
