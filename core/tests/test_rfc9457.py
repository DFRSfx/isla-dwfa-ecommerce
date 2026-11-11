from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.test import APIRequestFactory

from core.exceptions import problem_details_exception_handler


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
