from rest_framework import serializers

from core.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "username",
            "action",
            "resource_type",
            "resource_id",
            "details",
            "ip_address",
            "created_at",
        ]
        read_only_fields = fields
