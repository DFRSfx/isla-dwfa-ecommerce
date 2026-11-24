"""Endpoint de resumo por LLM: as duas variantes têm de responder de forma igual.

PT: o LLM é substituído por um httpx.MockTransport; as vistas são chamadas diretamente
(sem URLconf), porque a URL só serve a variante escolhida por SUMMARY_MODE.
EN: the LLM is replaced by an httpx.MockTransport; views are called directly (no
URLconf), because the URL only serves the variant picked by SUMMARY_MODE.
"""

import json

import httpx
import pytest
from asgiref.sync import async_to_sync
from django.test import RequestFactory

from shop import views_summary
from shop.factories import ProductFactory

LLM_BODY = {
    "model": "test-model",
    "choices": [{"message": {"role": "assistant", "content": " A fine product. "}}],
}


def llm_handler(status=200, body=LLM_BODY, timeout=False):
    def handler(request):
        if timeout:
            raise httpx.ReadTimeout("slow LLM", request=request)
        sent = json.loads(request.content)
        assert sent["max_tokens"] == 60 and sent["temperature"] == 0 and sent["seed"] == 42
        return httpx.Response(status, json=body)

    return handler


@pytest.fixture
def use_llm(monkeypatch):
    """Instala o mesmo transporte falso nos dois clientes · same fake in both clients."""

    def install(**kwargs):
        transport = httpx.MockTransport(llm_handler(**kwargs))
        monkeypatch.setattr(views_summary, "_sync_client", httpx.Client(transport=transport))
        monkeypatch.setattr(views_summary, "_async_client", httpx.AsyncClient(transport=transport))

    return install


def call(mode, pk):
    request = RequestFactory().post(f"/api/v1/products/{pk}/summary/")
    if mode == "sync":
        return views_summary.summary_sync(request, pk=pk)
    return async_to_sync(views_summary.summary_async)(request, pk=pk)


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["sync", "async"])
def test_returns_summary(mode, use_llm):
    use_llm()
    product = ProductFactory()
    response = call(mode, product.pk)
    body = json.loads(response.content)
    assert response.status_code == 200
    assert body["id"] == product.pk
    assert body["summary"] == "A fine product."
    assert body["model"] == "test-model"
    assert body["upstream_ms"] >= 0


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["sync", "async"])
def test_unknown_product_is_404(mode, use_llm):
    use_llm()
    assert call(mode, 999_999).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("mode", ["sync", "async"])
@pytest.mark.parametrize(
    ("kwargs", "status"),
    [({"status": 500}, 502), ({"body": {"unexpected": True}}, 502), ({"timeout": True}, 504)],
)
def test_llm_failures(mode, kwargs, status, use_llm):
    use_llm(**kwargs)
    assert call(mode, ProductFactory().pk).status_code == status


def test_get_is_rejected():
    request = RequestFactory().get("/api/v1/products/1/summary/")
    assert views_summary.summary_sync(request, pk=1).status_code == 405
