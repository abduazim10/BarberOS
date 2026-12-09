from __future__ import annotations

from django.db import models

from apps.core.ids import uuid7


class AuditEvent(models.Model):
    """Журнал значимых действий. Только добавление: UPDATE/DELETE запрещены триггером в БД.

    workspace_id хранится без внешнего ключа, чтобы запись пережила удаление данных барбера.
    """

    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=64)
    actor_telegram_id = models.BigIntegerField(null=True, blank=True)
    workspace_id = models.UUIDField(null=True, blank=True)
    object_type = models.CharField(max_length=64, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["workspace_id", "-created_at"], name="audit_ws_created_idx"),
            models.Index(fields=["object_type", "object_id"], name="audit_object_idx"),
        ]

    def __str__(self) -> str:
        return f"AuditEvent({self.action})"
