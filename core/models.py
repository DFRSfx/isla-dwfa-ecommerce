from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Registo imutável de auditoria de operações sensíveis do sistema.

    Audita transições de estado de encomendas, pagamentos, validação de cupões
    e operações de moderação de avaliações.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=60)
    resource_type = models.CharField(max_length=60)
    resource_id = models.CharField(max_length=60, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "-created_at"], name="core_audit_action_idx"),
            models.Index(fields=["resource_type", "-created_at"], name="core_audit_res_idx"),
        ]

    def __str__(self):
        user_str = self.user.username if self.user else "system/anon"
        return (
            f"[{self.created_at:%Y-%m-%d %H:%M:%S}] {user_str} -> "
            f"{self.action} on {self.resource_type}:{self.resource_id}"
        )
