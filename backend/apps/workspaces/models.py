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


class PlanCode(models.TextChoices):
    TARIFF_1 = "TARIFF_1", "Тариф 1"
    TARIFF_2 = "TARIFF_2", "Тариф 2 (с предоплатой)"


class Plan(BaseModel):
    """Тариф подписки (раздел 1.4). Отличаются только предоплатой; цену задаёт админ."""

    code = models.CharField(max_length=16, choices=PlanCode.choices, unique=True)
    name = models.CharField(max_length=64)
    price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    has_prepayment = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"Plan({self.code})"


DEFAULT_PAYMENT_WINDOW_MIN = 20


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
    # Профиль и место работы (раздел 3.2 спецификации). Барбер заполняет их в кабинете.
    description = models.CharField(max_length=1000, blank=True)
    place_description = models.CharField(max_length=1000, blank=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    timezone = models.CharField(max_length=64, default="Asia/Tashkent")
    currency = models.CharField(max_length=3, default="UZS")
    active_until = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    # Тариф выбирает админ при активации (этап 9). Пока не выбран — работает как тариф 1.
    plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # Карта для предоплаты (раздел 3.5). Её видят клиенты, поэтому это не секрет,
    # но в журнале номер хранится только маскированным.
    card_number = models.CharField(max_length=16, blank=True)
    card_holder = models.CharField(max_length=64, blank=True)
    # Сколько минут клиент держит время, пока оплачивает (меняет админ для каждого барбера, D6).
    payment_window_min = models.PositiveSmallIntegerField(default=DEFAULT_PAYMENT_WINDOW_MIN)

    @property
    def has_prepayment(self) -> bool:
        """Предоплата работает: тариф 2 и указана карта, на которую переводить."""
        return bool(self.plan and self.plan.has_prepayment and self.card_number)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("slug"), name="workspace_slug_unique_ci"),
            models.CheckConstraint(
                condition=models.Q(slug__regex=r"^[a-z0-9][a-z0-9_]{2,31}$"), name="workspace_slug_format"
            ),
            # Точка на карте задаётся целиком: либо обе координаты, либо ни одной.
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True, longitude__isnull=True)
                | models.Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180),
                name="workspace_coordinates_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(payment_window_min__gte=5, payment_window_min__lte=1440),
                name="workspace_payment_window_range",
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


def workspace_photo_path(instance: WorkspacePhoto, filename: str) -> str:
    # Имя файла случайное: исходное имя от пользователя не используем.
    return f"workspaces/{instance.workspace_id}/{instance.id}.jpg"


class WorkspacePhoto(TenantModel):
    """Фото барбера или его места работы. Первое по порядку — обложка в карточке."""

    image = models.ImageField(upload_to=workspace_photo_path)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta(TenantModel.Meta):
        ordering = ["sort_order", "created_at"]

    def __str__(self) -> str:
        return f"WorkspacePhoto({self.id})"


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
