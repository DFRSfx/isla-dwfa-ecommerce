import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_content_security_policy_header_present():
    """Valida se o cabeçalho Content-Security-Policy (CSP) é injetado nas respostas."""
    client = APIClient()
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert "Content-Security-Policy" in response

    csp = response["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "https://cdn.jsdelivr.net" in csp


@pytest.mark.django_db
def test_swagger_ui_has_csp():
    """Garante que a documentação da API em /api/docs/ também recebe o cabeçalho CSP."""
    client = APIClient()
    response = client.get("/api/docs/")
    assert response.status_code == 200
    assert "Content-Security-Policy" in response
