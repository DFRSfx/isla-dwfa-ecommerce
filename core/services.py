from typing import Any

from core.models import AuditLog


def log_audit(
    action: str,
    resource_type: str,
    resource_id: str | int = "",
    user: Any = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Regista uma entrada de auditoria na base de dados de forma resiliente."""
    valid_user = user if getattr(user, "is_authenticated", False) else None
    return AuditLog.objects.create(
        user=valid_user,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details=details or {},
        ip_address=ip_address,
    )
