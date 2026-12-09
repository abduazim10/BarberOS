from __future__ import annotations

from typing import Any

from django.db import models

from .ids import uuid7
from .tenant import TenantMismatch, require_current_workspace_id


class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class IdempotencyRecord(models.Model):
    """Ответ на запрос с заголовком Idempotency-Key (см. core/idempotency.py).

    scope включает Telegram-пользователя, поэтому чужой ключ не даёт доступа к чужому ответу.
    """

    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    scope = models.CharField(max_length=128)
    key = models.CharField(max_length=64)
    request_hash = models.CharField(max_length=64)
    status_code = models.PositiveSmallIntegerField(default=0)
    response = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["scope", "key"], name="idempotency_unique_key")]

    def __str__(self) -> str:
        return f"IdempotencyRecord({self.scope}, {self.key})"


class TenantManager(models.Manager[Any]):
    """Менеджер по умолчанию для данных барбера: только строки текущего workspace.

    Без контекста бросает TenantContextMissing — ошибка видна сразу, а не утечкой данных.
    Для платформенных операций есть явный `Model.all_tenants`.
    """

    def get_queryset(self) -> models.QuerySet[Any]:
        workspace_id = require_current_workspace_id()
        return super().get_queryset().filter(workspace_id=workspace_id)


class TenantModel(BaseModel):
    """Строка, принадлежащая одному рабочему пространству барбера. Таблица защищена RLS."""

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="+")

    objects = TenantManager()
    all_tenants = models.Manager()  # noqa: DJ012 — это менеджер, а не поле; objects должен идти первым

    class Meta:
        abstract = True
        base_manager_name = "all_tenants"

    def save(self, *args: Any, **kwargs: Any) -> None:
        current = require_current_workspace_id()
        if self.workspace_id is None:
            self.workspace_id = current
        elif self.workspace_id != current:
            raise TenantMismatch("Нельзя сохранить строку другого рабочего пространства")
        super().save(*args, **kwargs)
