from __future__ import annotations

from django.db import models

from apps.core.models import BaseModel


class Language(models.TextChoices):
    RU = "ru", "Русский"
    UZ = "uz", "O‘zbekcha"


class TelegramUser(BaseModel):
    """Человек в Telegram. Роль (админ / барбер / клиент) определяется отдельно, на сервере."""

    telegram_id = models.BigIntegerField(unique=True)
    first_name = models.CharField(max_length=128, blank=True)
    last_name = models.CharField(max_length=128, blank=True)
    username = models.CharField(max_length=64, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.RU)
    phone = models.CharField(max_length=20, blank=True)  # E.164, только из контакта Telegram
    phone_verified_at = models.DateTimeField(null=True, blank=True)
    bot_blocked_at = models.DateTimeField(null=True, blank=True)
    last_auth_at = models.DateTimeField(null=True, blank=True)
    # Когда пользователь сам выбрал язык. Пока пусто — бот при первом /start предложит выбор.
    language_chosen_at = models.DateTimeField(null=True, blank=True)
    # Ссылка /start, которую нужно продолжить после выбора языка или отправки контакта
    # (например, «b_aziz» или «inv_...»). Хранится в БД, чтобы пережить перезапуск бота.
    pending_start_payload = models.CharField(max_length=64, blank=True)
    # Действие, которое ждёт следующего текстового сообщения в боте.
    # Сейчас одно: «cancel:<id записи>» — барбер нажал [Отменить] и должен написать причину.
    pending_action = models.CharField(max_length=64, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(telegram_id__gt=0), name="tg_user_id_positive")]

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part).strip()

    @property
    def has_verified_phone(self) -> bool:
        return bool(self.phone and self.phone_verified_at)

    def __str__(self) -> str:
        return f"TelegramUser({self.telegram_id})"

    # Совместимость с DRF: request.user.is_authenticated
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False


class AuthSession(BaseModel):
    """Сессия Mini App. В БД хранится только SHA-256 токена; сам токен видит лишь клиент."""

    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    is_admin = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user"], condition=models.Q(revoked_at__isnull=True), name="session_user_active_idx")
        ]
