from __future__ import annotations

from django.db import models

from apps.core.models import BaseModel


class NotificationStatus(models.TextChoices):
    PENDING = "pending", "Ждёт отправки"
    SENT = "sent", "Отправлено"
    FAILED = "failed", "Не доставлено"
    CANCELLED = "cancelled", "Отменено"  # например, напоминание по отменённой записи


class NotificationKind(models.TextChoices):
    """Что это за сообщение (раздел 6 спецификации)."""

    NEW_APPOINTMENT = "new_appointment", "Новая запись (барберу)"
    CONFIRMED = "confirmed", "Запись подтверждена (клиенту)"
    RESCHEDULED = "rescheduled", "Перенос (другой стороне)"
    CANCELLED = "cancelled", "Отмена (другой стороне)"
    REMINDER_24H = "reminder_24h", "Напоминание за 24 часа"
    REMINDER_2H = "reminder_2h", "Напоминание за 2 часа"
    ATTENDANCE = "attendance", "«Клиент пришёл?» (барберу)"
    ATTENDANCE_REPEAT = "attendance_repeat", "«Клиент пришёл?» повторно через 12 ч"
    PAYMENT_DETAILS = "payment_details", "Реквизиты для предоплаты (клиенту)"
    RECEIPT_REQUEST = "receipt_request", "Просьба прислать чек (клиенту)"
    RECEIPT = "receipt", "Чек клиента (барберу)"
    PAYMENT_REVIEW_REMINDER = "payment_reminder", "Напоминание проверить оплату через 1 ч"
    HOLD_EXPIRED = "hold_expired", "Бронь истекла (клиенту)"
    CARD_CHANGED = "card_changed", "Карта изменена (барберу)"
    SUBSCRIPTION_ACTIVATED = "sub_activated", "Подписка активирована (барберу)"
    SUBSCRIPTION_STOPPED = "sub_stopped", "Подписка остановлена (барберу)"
    SUBSCRIPTION_ENDING = "sub_ending", "Подписка заканчивается (барберу)"
    ADMIN_CONFIRM = "admin_confirm", "Подтвердите действие (админу)"
    ADMIN_SUMMARY = "admin_summary", "Ежедневная сводка (админу)"
    CLIENT_CANT_COME = "client_cant_come", "Клиент не сможет прийти (барберу)"
    CARD_UNPIN = "card_unpin", "Открепить карточку записи (клиенту)"
    RATING_REQUEST = "rating_request", "Просьба оценить визит (клиенту)"
    SHOP_NEW_APPOINTMENT = "shop_new_appointment", "Запись к мастеру шопа (владельцу шопа)"
    SHOP_SUMMARY = "shop_summary", "Ежедневная сводка барбершопа (владельцу)"
    SHOP_OWNER_CHANGED = "shop_owner_changed", "Владелец шопа изменил кабинет (мастеру)"
    BROADCAST = "broadcast", "Рассылка барбера (клиенту)"
    COMEBACK = "comeback", "«Пора подстричься?» (клиенту)"


class NotificationAction(models.TextChoices):
    """Что воркер делает с сообщением. Обычно — просто отправляет текст."""

    SEND = "", "Отправить текст (или вложение)"
    # Нарисовать картинку «Вы записаны» по записи, отправить и закрепить (D39).
    BOOKING_CARD = "booking_card", "Карточка записи"
    # Открепить ранее закреплённую карточку записи.
    UNPIN_CARD = "unpin_card", "Открепить карточку"


class Notification(BaseModel):
    """Одно сообщение в очереди (outbox).

    Создаётся в той же транзакции, что и изменение записи: если запись не сохранилась,
    не появится и сообщение. Воркер (sender.py) отправляет строки, у которых наступил send_after.

    Это системная таблица без RLS: её читает только воркер, а текст уже готов к отправке.
    """

    recipient = models.ForeignKey("identity.TelegramUser", on_delete=models.CASCADE, related_name="+")
    chat_id = models.BigIntegerField()  # Telegram ID получателя на момент постановки в очередь
    kind = models.CharField(max_length=24, choices=NotificationKind.choices)
    text = models.TextField()  # HTML, пользовательский текст уже экранирован
    # Кнопки под сообщением: [[{"text": "...", "callback_data": "..."}], ...]
    buttons = models.JSONField(default=list, blank=True)
    # Вложение из Telegram (чек клиента): отправляем тот же файл по file_id, сам файл не храним.
    media_type = models.CharField(max_length=8, blank=True)  # "" | "photo" | "document"
    media_file_id = models.CharField(max_length=256, blank=True)
    action = models.CharField(max_length=16, choices=NotificationAction.choices, blank=True, default="")
    send_after = models.DateTimeField()
    status = models.CharField(max_length=12, choices=NotificationStatus.choices, default=NotificationStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    # Для отмены и аудита: к какому барберу и какой записи относится сообщение.
    workspace_id = models.UUIDField(null=True, blank=True)
    appointment_id = models.UUIDField(null=True, blank=True)
    # Ключ от дублей: одно и то же напоминание к одной версии записи не создаётся дважды.
    dedupe_key = models.CharField(max_length=100, null=True, blank=True, unique=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "send_after"], name="notification_due_idx"),
            models.Index(fields=["appointment_id", "status"], name="notification_appt_idx"),
        ]

    def __str__(self) -> str:
        return f"Notification({self.kind}, {self.status})"
