"""Middlewares transversais: cabeçalho CSP (Ficha 03) e medição/logs de pedidos (Ficha 06)."""

import logging
import re
import time
from uuid import uuid4

from django.conf import settings
from django.db import connection

from core.metrics import REQUEST_DB_DURATION_MS, REQUEST_DB_QUERIES

request_logger = logging.getLogger("core.request")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class ContentSecurityPolicyMiddleware:
    """Injeta o cabeçalho Content-Security-Policy (CSP) nas respostas HTTP.

    Mitiga riscos de XSS, clickjacking e injeção de conteúdo malicioso,
    permitindo carregar recursos locais e os assets estáticos do Swagger UI (CDN).
    """

    DEFAULT_POLICY = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "img-src 'self' data: https:; "
        "font-src 'self' data: https://cdn.jsdelivr.net; "
        "object-src 'none'; "
        "frame-ancestors 'none';"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        policy = getattr(settings, "CONTENT_SECURITY_POLICY", self.DEFAULT_POLICY)
        if policy and "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = policy
        return response


class RequestLogMiddleware:
    """Mede duração total, número de queries e tempo de BD em cada pedido.

    - Adiciona o cabeçalho `Server-Timing: app;dur=..., db;dur=...;desc="N queries"`.
    - Regista uma linha estruturada (sem PII: só `user_id`, nunca email/nome/token).
    - Alimenta os histogramas Prometheus `shop_request_db_queries` e `shop_request_db_duration_ms`.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        db_queries = 0
        db_seconds = 0.0

        def _track_query(execute, sql, params, many, context):
            nonlocal db_queries, db_seconds
            t0 = time.perf_counter()
            try:
                return execute(sql, params, many, context)
            finally:
                db_queries += 1
                db_seconds += time.perf_counter() - t0

        raw_request_id = request.headers.get("X-Request-ID", "")
        request_id = raw_request_id if _REQUEST_ID_RE.match(raw_request_id) else uuid4().hex[:12]
        start = time.perf_counter()
        with connection.execute_wrapper(_track_query):
            response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        db_ms = round(db_seconds * 1000, 2)

        match = getattr(request, "resolver_match", None)
        view_name = (match.view_name if match and match.view_name else None) or "unmatched"
        user = getattr(request, "user", None)
        user_id = getattr(request, "_audit_user_id", None)
        if user_id is None and user is not None and user.is_authenticated:
            user_id = user.pk

        response["Server-Timing"] = (
            f'app;dur={duration_ms}, db;dur={db_ms};desc="{db_queries} queries"'
        )
        response["X-Request-ID"] = request_id

        if request.path != "/metrics":
            REQUEST_DB_QUERIES.labels(view=view_name).observe(db_queries)
            REQUEST_DB_DURATION_MS.labels(view=view_name).observe(db_ms)
            request_logger.info(
                "%s %s -> %s (%.1f ms, %d queries, db %.1f ms)",
                request.method,
                view_name,
                response.status_code,
                duration_ms,
                db_queries,
                db_ms,
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "view": view_name,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                    "db_queries": db_queries,
                    "db_ms": db_ms,
                    "user_id": user_id,
                },
            )

        return response
