"""Постановка сообщений в очередь и их отмена. Вызывается из доменных сервисов внутри транзакции."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.identity.models import TelegramUser

from .models import Notification, NotificationKind, NotificationStatus


def enqueue(
    recipient: TelegramUser | None,
    kind: NotificationKind,
    text: str,
    *,
    buttons: list[list[dict[str, Any]]] | None = None,
    send_after: datetime | None = None,
    workspace_id: uuid.UUID | None = None,
    appointment_id: uuid.UUID | None = None,
    dedupe_key: str | None = None,
    media: str = "",
    action: str = "",
) -> Notification | None:
    """Поставить сообщение в очередь. Возвращает None, если отправлять некому или незачем:

    - получателя нет (клиент без Telegram, раздел 3.13);
    - получатель заблокировал бота;
    - момент отправки уже прошёл (например, запись создана меньше чем за 2 часа до начала —
      напоминание за 2 часа не нужно, раздел 3.7);
    - такое сообщение уже стоит в очереди (тот же dedupe_key).

    media — вложение Telegram «photo:<file_id>» или «document:<file_id>»; text станет подписью.
    action — особая отправка (NotificationAction): карточка записи или открепление карточки.
    """
    media_type, _, media_file_id = media.partition(":")
    now = timezone.now()
    if recipient is None or recipient.bot_blocked_at is not None:
        return None
    if send_after is not None and send_after <= now:
        return None
    try:
        with transaction.atomic():  # точка сохранения: дубль не ломает внешнюю транзакцию
            return Notification.objects.create(
                recipient=recipient,
                chat_id=recipient.telegram_id,
                kind=kind,
                text=text,
                buttons=buttons or [],
                send_after=send_after or now,
                workspace_id=workspace_id,
                appointment_id=appointment_id,
                dedupe_key=dedupe_key,
                media_type=media_type,
                media_file_id=media_file_id,
                action=action,
            )
    except IntegrityError:
        if dedupe_key is None:
            raise
        return None


def cancel_pending(appointment_id: uuid.UUID, kinds: list[NotificationKind] | None = None) -> int:
    """Снять неотправленные сообщения по записи (при переносе, отмене, отметке прихода)."""
    pending = Notification.objects.filter(appointment_id=appointment_id, status=NotificationStatus.PENDING)
    if kinds is not None:
        pending = pending.filter(kind__in=kinds)
    return pending.update(status=NotificationStatus.CANCELLED, updated_at=timezone.now())


def callback_button(text: str, data: str) -> dict[str, str]:
    return {"text": text, "callback_data": data}


def url_button(text: str, url: str) -> dict[str, str]:
    return {"text": text, "url": url}


def web_app_button(text: str, url: str) -> dict[str, Any]:
    """Кнопка, которая открывает Mini App (работает в личном чате с ботом)."""
    return {"text": text, "web_app": {"url": url}}
