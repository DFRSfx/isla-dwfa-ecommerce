"""Autenticação JWT com propagação do user_id para os logs estruturados (RequestLogMiddleware)."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme
from rest_framework_simplejwt.authentication import JWTAuthentication


class LoggingJWTAuthentication(JWTAuthentication):
    """Guarda o ``user_id`` autenticado no ``HttpRequest`` subjacente.

    O ``RequestLogMiddleware`` corre fora de ``APIView.dispatch()`` e, sem isto, via
    ``request.user`` como ``AnonymousUser`` em pedidos autenticados por Bearer JWT.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user, _token = result
            raw_request = getattr(request, "_request", request)
            raw_request._audit_user_id = user.pk
        return result


class LoggingJWTScheme(SimpleJWTScheme):
    """Mantém o mesmo esquema Bearer JWT no OpenAPI (schema.yaml inalterado)."""

    target_class = "core.auth.LoggingJWTAuthentication"
    name = "jwtAuth"
