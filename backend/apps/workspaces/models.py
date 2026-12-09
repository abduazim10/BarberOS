from __future__ import annotations

from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import BaseModel, TenantModel


class WorkspaceStatus(models.TextChoices):
    PENDING_ACTIVATION = "pending_activation", "Ожидает активации"
    ACTIVE = "active", "Активен"
    STOPPED = "stopped", "Остановлен"
    PENDING_DELETION = "pending_deletion", "Ожидает удаления"


# Статусы, при которых кабинет барбера работает (остановленный — нет, раздел 3.11).
WORKING_STATUSES = frozenset({WorkspaceStatus.PENDING_ACTIVATION, WorkspaceStatus.ACTIVE})

slug_validator = RegexValidator(r"^[a-z0-9][a-z0-9_]{2,31}$", "Только латиница, цифры и _, от 3 до 32 символов")


class Workspace(BaseModel):
    """Рабочее пространство одного барбера — граница изоляции данных (tenant).

    Сама таблица не под RLS: по ней определяется роль и открывается страница барбера по slug.
    Под RLS — все таблицы с полем workspace_id (TenantModel).
    """

    owner = models.OneToOneField("identity.TelegramUser", on_delete=models.PROTECT, related_name="workspace")
    slug = models.CharField(max_length=32, validators=[slug_validator])
    display_name = models.CharField(max_length=128)
    status = models.CharField(
        max_length=24, choices=WorkspaceStatus.choices, default=WorkspaceStatus.PENDING_ACTIVATION
    )
    timezone = models.CharField(max_length=64, default="Asia/Tashkent")
    currency = models.CharField(max_length=3, default="UZS")
    active_until = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("slug"), name="workspace_slug_unique_ci"),
            models.CheckConstraint(
                condition=models.Q(slug__regex=r"^[a-z0-9][a-z0-9_]{2,31}$"), name="workspace_slug_format"
            ),
        ]

    def __str__(self) -> str:
        return f"Workspace({self.slug})"


class Invite(BaseModel):
    """Одноразовое приглашение барбера (раздел 3.2 спецификации).

    Админ создаёт приглашение и отправляет ссылку t.me/<бот>?start=inv_<токен>.
    В БД хранится только SHA-256 токена — утечка базы не даёт рабочих ссылок.
    """

    token_hash = models.CharField(max_length=64, unique=True)
    created_by_telegram_id = models.BigIntegerField(null=True, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    used_by = models.ForeignKey(
        "identity.TelegramUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    workspace = models.ForeignKey(Workspace, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    def __str__(self) -> str:
        return f"Invite({self.id})"


class BookingSettings(TenantModel):
    """Правила записи барбера (раздел 4.1 спецификации)."""

    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="+")
    slot_step_min = models.PositiveSmallIntegerField(default=15)
    min_lead_min = models.PositiveIntegerField(default=60)
    max_advance_days = models.PositiveSmallIntegerField(default=30)

    class Meta(TenantModel.Meta):  # наследуем base_manager_name от TenantModel
        constraints = [
            models.CheckConstraint(
                condition=models.Q(slot_step_min__gte=5, slot_step_min__lte=120), name="booking_slot_step_range"
            ),
            models.CheckConstraint(condition=models.Q(min_lead_min__lte=7 * 24 * 60), name="booking_min_lead_range"),
            models.CheckConstraint(
                condition=models.Q(max_advance_days__gte=1, max_advance_days__lte=365), name="booking_advance_range"
            ),
        ]
