import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import CategoryFactory, CustomerFactory, OrderFactory, ProductFactory
from shop.models import OrderStatus

# --- Parte 1: JWT (login, refresh, /me/) -------------------------------------------------


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    # O throttling guarda contadores na cache; cada teste começa do zero
    # Throttling keeps counters in the cache; every test starts from zero
    cache.clear()
    yield
    cache.clear()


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
    codes = [login("ninguem", "errada").status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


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


@pytest.mark.parametrize("path", ["/api/v1/products/", "/api/v1/categories/"])
@pytest.mark.parametrize("role", ["anon", "customer", "gestor"])
def test_catalog_reads_are_public(actors, role, path):
    ProductFactory()
    assert as_(actors[role]).get(path).status_code == 200


@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 403), ("gestor", 201)])
def test_create_product_by_role(actors, role, expected):
    body = {
        "name": "Lamp",
        "slug": "lamp",
        "sku": "LAMP-1",
        "price": "9.90",
        "stock": 3,
        "category": CategoryFactory().id,
    }
    assert as_(actors[role]).post("/api/v1/products/", body).status_code == expected


@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 403), ("gestor", 200)])
def test_patch_product_by_role(actors, role, expected):
    product = ProductFactory()
    r = as_(actors[role]).patch(f"/api/v1/products/{product.id}/", {"stock": 10})
    assert r.status_code == expected


@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", "own"), ("gestor", "all")])
def test_list_orders_by_role(actors, role, expected):
    own = OrderFactory(customer=CustomerFactory(user=actors["customer"]))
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


@pytest.mark.parametrize(
    "method,suffix", [("get", ""), ("patch", ""), ("delete", ""), ("post", "pay/")]
)
def test_other_customers_order_is_404(actors, method, suffix):
    """Não se confirma que a encomenda existe · we don't confirm the order exists."""
    other = OrderFactory(status=OrderStatus.PENDING)
    r = getattr(as_(actors["customer"]), method)(f"/api/v1/orders/{other.id}/{suffix}")
    assert r.status_code == 404
    other.refresh_from_db()
    assert other.status == OrderStatus.PENDING


def test_gestor_can_pay_any_order(actors):
    order = OrderFactory(status=OrderStatus.PENDING)
    assert as_(actors["gestor"]).post(f"/api/v1/orders/{order.id}/pay/").status_code == 200


@pytest.mark.parametrize(
    "path", ["/api/v1/customers/", "/api/v1/payments/", "/api/v1/order-items/"]
)
@pytest.mark.parametrize("role,expected", [("anon", 401), ("customer", 403), ("gestor", 200)])
def test_backoffice_endpoints_are_gestor_only(actors, role, expected, path):
    assert as_(actors[role]).get(path).status_code == expected


# --- Parte 3: read_only_fields -----------------------------------------------------------


def test_owner_cannot_patch_status(actors):
    order = OrderFactory(
        customer=CustomerFactory(user=actors["customer"]), status=OrderStatus.PENDING
    )
    r = as_(actors["customer"]).patch(
        f"/api/v1/orders/{order.id}/", {"status": "paid"}, format="json"
    )
    assert r.status_code == 200
    order.refresh_from_db()
    assert order.status == OrderStatus.PENDING


def test_create_order_ignores_customer_in_body(actors):
    """perform_create usa request.user; o customer do corpo é ignorado (read-only)."""
    victim = CustomerFactory()
    product = ProductFactory(stock=5)
    body = {
        "customer": victim.id,
        "shipping_address": "Rua X, 1",
        "items": [{"product": product.id, "quantity": 1}],
    }
    r = as_(actors["customer"]).post("/api/v1/orders/", body, format="json")
    assert r.status_code == 201
    assert r.json()["customer_username"] == actors["customer"].username
    assert victim.orders.count() == 0
