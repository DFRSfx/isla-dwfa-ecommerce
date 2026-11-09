"""Middleware de segurança para injeção de cabeçalhos HTTP Content-Security-Policy (CSP)."""

from django.conf import settings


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
