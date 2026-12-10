from __future__ import annotations

from django.db import models

from apps.core.models import BaseModel


class ConfirmAction(models.TextChoices):
    STOP = "stop", "Остановить барбера"
    DELETE = "delete", "Удалить данные барбера"


class AdminConfirmation(BaseModel):
    """Опасное действие, которое админ должен подтвердить кнопкой в чате бота (раздел 3.10).

    Подтвердить может только тот же админ, один раз и в течение CONFIRMATION_TTL.
    workspace хранится как ID без внешнего ключа: после удаления барбера запись остаётся.
    """

    admin_telegram_id = models.BigIntegerField()
    action = models.CharField(max_length=8, choices=ConfirmAction.choices)
    workspace_id = models.UUIDField()
    workspace_slug = models.CharField(max_length=32)  # для понятного текста, даже если барбер удалён
    expires_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"AdminConfirmation({self.action}, {self.workspace_slug})"
