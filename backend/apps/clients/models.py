from __future__ import annotations

from django.db import models

from apps.core.models import TenantModel


class PhoneSource(models.TextChoices):
    TELEGRAM = "telegram", "Подтверждён Telegram"
    BARBER = "barber", "Введён барбером"


class CreatedBy(models.TextChoices):
    CLIENT = "client", "Клиент сам"
    BARBER = "barber", "Барбер вручную"


class Client(TenantModel):
    """Карточка клиента у конкретного барбера (раздел 7 спецификации).

    Один человек может быть клиентом нескольких барберов — у каждого своя карточка,
    и барбер видит только свои. Таблица под RLS; сам клиент может читать свои карточки
    во всех пространствах через политику own_rows_read.
    """

    telegram_user = models.ForeignKey(
        "identity.TelegramUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    name = models.CharField(max_length=128)
    phone = models.CharField(max_length=20, blank=True)
    phone_source = models.CharField(max_length=16, choices=PhoneSource.choices, blank=True)
    notes = models.TextField(blank=True)
    is_blocked = models.BooleanField(default=False)
    blocked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.CharField(max_length=16, choices=CreatedBy.choices, default=CreatedBy.CLIENT)
    # Ссылка привязки к Telegram для клиента, которого барбер завёл вручную (раздел 3.13).
    # В БД только SHA-256 токена; после привязки или 5 неудачных сверок номера поле очищается.
    link_token_hash = models.CharField(max_length=64, null=True, blank=True, unique=True)
    link_failed_attempts = models.PositiveSmallIntegerField(default=0)
    linked_at = models.DateTimeField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        constraints = [
            # Один Telegram-аккаунт — одна карточка у одного барбера. Телефон не уникален:
            # барбер может завести дубли (решение D16).
            models.UniqueConstraint(
                fields=["workspace", "telegram_user"],
                condition=models.Q(telegram_user__isnull=False),
                name="client_unique_telegram_per_workspace",
            ),
        ]

    def __str__(self) -> str:
        return f"Client({self.name})"


class Broadcast(TenantModel):
    """Рассылка барбера своим клиентам через бота (D59). Хранится, чтобы считать лимит в день."""

    text = models.CharField(max_length=2000)
    recipients = models.PositiveIntegerField()
    sent_by_telegram_id = models.BigIntegerField()

    class Meta(TenantModel.Meta):
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Broadcast({self.recipients})"
