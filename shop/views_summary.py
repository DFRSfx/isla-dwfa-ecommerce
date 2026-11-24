"""POST /api/v1/products/{id}/summary/ — resumo de uma frase gerado por um LLM.

PT: duas implementações do mesmo endpoint para o trabalho de investigação (research/).
A síncrona corre em WSGI (Gunicorn gthread), a assíncrona em ASGI (Uvicorn). Fora do
DRF de propósito: as duas usam o mesmo código exceto o modo síncrono/assíncrono. Mesmo
cliente HTTP (httpx) nas duas, com timeout e sem retries.
EN: two implementations of the same endpoint for the research study (research/). The
sync one runs under WSGI (Gunicorn gthread), the async one under ASGI (Uvicorn). Kept
outside DRF on purpose so both share all code except the sync/async mode. Same HTTP
client (httpx) in both, with a timeout and no retries.
"""

import time

import httpx
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from shop.models import Product
from shop.summary import UpstreamError, build_payload, chat_url, headers, parse_summary

# Um cliente por processo, com pool de ligações · one client per process, pooled
_sync_client = None
_async_client = None


def _get_sync_client():
    global _sync_client
    if _sync_client is None:
        _sync_client = httpx.Client(timeout=settings.LLM_TIMEOUT_S)
    return _sync_client


def _get_async_client():
    # Criado dentro do event loop do worker (Uvicorn: um loop por processo)
    # Created inside the worker's event loop (Uvicorn: one loop per process)
    global _async_client
    if _async_client is None:
        _async_client = httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_S)
    return _async_client


def _ok(product_id, summary, model, upstream_ms):
    return JsonResponse(
        {"id": product_id, "summary": summary, "model": model, "upstream_ms": upstream_ms}
    )


def _error(status, detail, upstream_ms=None):
    return JsonResponse({"detail": detail, "upstream_ms": upstream_ms}, status=status)


@csrf_exempt
@require_POST
def summary_sync(request, pk):
    try:
        product = Product.objects.select_related("category").get(pk=pk, is_active=True)
    except Product.DoesNotExist:
        return _error(404, "product not found")

    start = time.perf_counter()
    try:
        resp = _get_sync_client().post(chat_url(), json=build_payload(product), headers=headers())
        upstream_ms = (time.perf_counter() - start) * 1000
        summary, model = parse_summary(resp.status_code, resp.json())
    except httpx.TimeoutException:
        return _error(504, "LLM timeout", (time.perf_counter() - start) * 1000)
    except (httpx.HTTPError, ValueError, UpstreamError) as exc:
        return _error(502, str(exc), (time.perf_counter() - start) * 1000)
    return _ok(product.pk, summary, model, upstream_ms)


@csrf_exempt
@require_POST
async def summary_async(request, pk):
    try:
        # Em Django 5.2 o aget corre o get numa thread (sync_to_async)
        # In Django 5.2 aget runs get in a thread (sync_to_async)
        product = await Product.objects.select_related("category").aget(pk=pk, is_active=True)
    except Product.DoesNotExist:
        return _error(404, "product not found")

    start = time.perf_counter()
    try:
        resp = await _get_async_client().post(
            chat_url(), json=build_payload(product), headers=headers()
        )
        upstream_ms = (time.perf_counter() - start) * 1000
        summary, model = parse_summary(resp.status_code, resp.json())
    except httpx.TimeoutException:
        return _error(504, "LLM timeout", (time.perf_counter() - start) * 1000)
    except (httpx.HTTPError, ValueError, UpstreamError) as exc:
        return _error(502, str(exc), (time.perf_counter() - start) * 1000)
    return _ok(product.pk, summary, model, upstream_ms)
