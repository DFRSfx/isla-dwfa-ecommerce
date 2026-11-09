from django.db import OperationalError, connection
from django.http import JsonResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.filters import OrderingFilter, SearchFilter

from core.models import AuditLog
from core.serializers import AuditLogSerializer
from shop.permissions import IsGestor


def health(request):
    """GET /api/health/ — 200 if the app can talk to PostgreSQL, 503 otherwise.

    PT: a vista decide o código de estado — se a base de dados não responde, a
    aplicação não está "saudável": 503 Service Unavailable, nunca 500/traceback.
    EN: the view decides the status code — when the database does not answer,
    the app is not healthy: 503 Service Unavailable, never a 500/traceback.
    """
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
    except OperationalError:
        return JsonResponse({"status": "degraded", "db": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "db": "ok"})


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet de consulta do histórico de auditoria (exclusivo para gestores)."""

    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsGestor]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["action", "resource_type"]
    search_fields = ["action", "resource_type", "resource_id", "user__username"]
    ordering_fields = ["created_at", "action"]
    ordering = ["-created_at"]
