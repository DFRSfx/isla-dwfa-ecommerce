import pytest
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.test import APIClient, APIRequestFactory

from core.exceptions import problem_details_exception_handler
from shop.factories import CustomerFactory, ProductFactory


def test_rfc9457_formats_validation_error():
    factory = APIRequestFactory()
    request = factory.post("/api/v1/orders/")
    exc = ValidationError(
        {"quantity": ["Stock insuficiente"], "shipping_address": ["Campo obrigatório"]}
    )
    context = {"request": request}

    response = problem_details_exception_handler(exc, context)

    assert response is not None
    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"

    data = response.data
    assert data["type"] == "https://datatracker.ietf.org/doc/html/rfc9457"
    assert data["title"] == "Bad Request"
    assert data["status"] == 400
    assert data["instance"] == "/api/v1/orders/"
    assert "quantity" in data
    assert "invalid_params" in data
    assert any(p["name"] == "quantity" and "Stock" in p["reason"] for p in data["invalid_params"])


def test_rfc9457_formats_auth_failed():
    factory = APIRequestFactory()
    request = factory.get("/api/v1/orders/")
    exc = AuthenticationFailed("Token inválido ou expirado.")
    context = {"request": request}

    response = problem_details_exception_handler(exc, context)

    assert response is not None
    assert response.status_code == 401
    assert response["Content-Type"] == "application/problem+json"

    data = response.data
    assert data["status"] == 401
    assert data["title"] == "Unauthorized"
    assert data["detail"] == "Token inválido ou expirado."


def test_rfc9457_flattens_nested_item_errors():
    """Nested serializer errors become dotted names, never Python reprs or empty entries."""
    factory = APIRequestFactory()
    request = factory.post("/api/v1/orders/")
    exc = ValidationError(
        {
            "items": [{}, {"quantity": ["Only 3 in stock."]}],
            "shipping_address": ["This field is required."],
        }
    )

    response = problem_details_exception_handler(exc, {"request": request})

    params = response.data["invalid_params"]
    assert {"name": "items[1].quantity", "reason": "Only 3 in stock."} in params
    assert {"name": "shipping_address", "reason": "This field is required."} in params
    assert len(params) == 2
    assert all("ErrorDetail" not in p["reason"] for p in params)
    # The raw nested structure stays available for field-level lookups.
    assert response.data["items"][1]["quantity"] == ["Only 3 in stock."]


def test_rfc9457_non_validation_error_has_no_invalid_params():
    factory = APIRequestFactory()
    request = factory.get("/api/v1/orders/")
    exc = AuthenticationFailed("Token inválido ou expirado.")

    response = problem_details_exception_handler(exc, {"request": request})

    assert "invalid_params" not in response.data


@pytest.mark.django_db
def test_rfc9457_real_api_response_is_problem_json_with_item_field_names():
    """
    Through the full DRF stack (renderer included), not just the handler: the
    Content-Type must survive rendering and nested item errors keep their index.
    """
    customer = CustomerFactory()
    client = APIClient()
    client.force_authenticate(user=customer.user)
    ok = ProductFactory(stock=10)
    short = ProductFactory(stock=2)

    response = client.post(
        "/api/v1/orders/",
        {
            "shipping_address": "Rua A, 1",
            "items": [{"product": ok.id, "quantity": 1}, {"product": short.id, "quantity": 5}],
        },
        format="json",
    )

    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == 400
    assert {"name": "items[1].quantity", "reason": "Only 2 in stock."} in body["invalid_params"]


@pytest.mark.django_db
def test_rfc9457_real_404_is_problem_json():
    response = APIClient().get("/api/v1/products/999999/")

    assert response.status_code == 404
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["instance"] == "/api/v1/products/999999/"
