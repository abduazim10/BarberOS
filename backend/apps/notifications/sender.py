"""Отправка сообщений из очереди (раздел 6 спецификации, решение D20).

Как воркер разбирает очередь:
1. Берёт порцию строк, у которых наступил send_after, с блокировкой FOR UPDATE SKIP LOCKED.
   Второй воркер пропустит уже взятые строки — одно сообщение не уйдёт дважды.
2. Отправляет каждую и тут же записывает результат в той же транзакции.

Ответы Telegram:
- ok → «отправлено»;
- 429 (слишком часто) → ждём retry_after секунд и пробуем снова, попытку не расходуем;
- 403 (пользователь заблокировал бота) → «не доставлено», отмечаем пользователя,
  остальные его сообщения снимаем — писать ему бесполезно, пока он снова не нажмёт /start;
- 400 (ошибка в самом сообщении) → «не доставлено» сразу, повтор не поможет;
- сбой сети или 5xx → повтор с нарастающей паузой, после MAX_ATTEMPTS — «не доставлено».

Если барбер остановлен (подписка остановлена, раздел 3.11), его сообщения не отправляются.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace, WorkspaceStatus

from .models import Notification, NotificationStatus
from .telegram_api import TelegramTransport, http_transport

logger = logging.getLogger(__name__)

BATCH_SIZE = 25
MAX_ATTEMPTS = 5
# Паузы между повторами после сбоев сети: 30 с, 2 мин, 10 мин, 30 мин.
RETRY_DELAYS = [timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=10), timedelta(minutes=30)]
# Telegram разрешает боту около 30 сообщений в секунду; держимся ниже.
PAUSE_BETWEEN_MESSAGES_SECONDS = 0.05


@dataclass
class BatchResult:
    sent: int = 0
    failed: int = 0
    retried: int = 0
    cancelled: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def handled(self) -> int:
        return self.sent + self.failed + self.retried + self.cancelled


def send_due(
    transport: TelegramTransport = http_transport, pause: float = PAUSE_BETWEEN_MESSAGES_SECONDS
) -> BatchResult:
    """Отправить одну порцию сообщений, которым пришло время."""
    result = BatchResult()
    with transaction.atomic():
        due = list(
            Notification.objects.select_for_update(skip_locked=True)
            .filter(status=NotificationStatus.PENDING, send_after__lte=timezone.now())
            .order_by("send_after")[:BATCH_SIZE]
        )
        stopped = _stopped_workspaces(due)
        for notification in due:
            if notification.workspace_id in stopped:
                _finish(notification, NotificationStatus.CANCELLED, "workspace_stopped")
                result.cancelled += 1
                continue
            _deliver(notification, transport, result)
            if pause:
                time.sleep(pause)
    return result


def _deliver(notification: Notification, transport: TelegramTransport, result: BatchResult) -> None:
    try:
        response = transport(_method(notification), _payload(notification))
    except OSError as error:  # сеть, таймаут
        _retry_later(notification, f"network: {type(error).__name__}", result)
        return

    if response.get("ok"):
        notification.status = NotificationStatus.SENT
        notification.sent_at = timezone.now()
        notification.attempts += 1
        notification.last_error = ""
        notification.save(update_fields=["status", "sent_at", "attempts", "last_error", "updated_at"])
        result.sent += 1
        return

    code = int(response.get("error_code") or 0)
    description = str(response.get("description", ""))[:200]
    if code == 429:
        wait = int((response.get("parameters") or {}).get("retry_after") or 5)
        notification.send_after = timezone.now() + timedelta(seconds=wait)
        notification.last_error = f"429 retry_after={wait}"
        notification.save(update_fields=["send_after", "last_error", "updated_at"])
        result.retried += 1
    elif code == 403:
        _finish(notification, NotificationStatus.FAILED, f"403 {description}")
        _mark_bot_blocked(notification.recipient_id)
        result.failed += 1
    elif code == 400:
        _finish(notification, NotificationStatus.FAILED, f"400 {description}")
        logger.error("Telegram отклонил сообщение %s: %s", notification.id, description)
        result.failed += 1
    else:
        _retry_later(notification, f"{code} {description}", result)


def _retry_later(notification: Notification, error: str, result: BatchResult) -> None:
    notification.attempts += 1
    if notification.attempts >= MAX_ATTEMPTS:
        _finish(notification, NotificationStatus.FAILED, error)
        logger.error("Сообщение %s не доставлено после %s попыток: %s", notification.id, MAX_ATTEMPTS, error)
        result.failed += 1
        return
    delay = RETRY_DELAYS[min(notification.attempts - 1, len(RETRY_DELAYS) - 1)]
    notification.send_after = timezone.now() + delay
    notification.last_error = error[:300]
    notification.save(update_fields=["attempts", "send_after", "last_error", "updated_at"])
    result.retried += 1


def _finish(notification: Notification, status: NotificationStatus, error: str) -> None:
    notification.status = status
    notification.last_error = error[:300]
    notification.save(update_fields=["status", "last_error", "attempts", "updated_at"])


def _mark_bot_blocked(user_id: uuid.UUID) -> None:
    """Пользователь заблокировал бота: больше ему не пишем, пока он сам не вернётся (/start)."""
    now = timezone.now()
    TelegramUser.objects.filter(pk=user_id, bot_blocked_at__isnull=True).update(bot_blocked_at=now)
    Notification.objects.filter(recipient_id=user_id, status=NotificationStatus.PENDING).update(
        status=NotificationStatus.CANCELLED, last_error="bot_blocked", updated_at=now
    )


def _stopped_workspaces(batch: list[Notification]) -> set[Any]:
    ids = {item.workspace_id for item in batch if item.workspace_id}
    if not ids:
        return set()
    return set(Workspace.objects.filter(id__in=ids, status=WorkspaceStatus.STOPPED).values_list("id", flat=True))


MEDIA_METHODS = {"photo": "sendPhoto", "document": "sendDocument"}


def _method(notification: Notification) -> str:
    return MEDIA_METHODS.get(notification.media_type, "sendMessage")


def _payload(notification: Notification) -> dict[str, Any]:
    payload: dict[str, Any] = {"chat_id": notification.chat_id, "parse_mode": "HTML"}
    if notification.media_type in MEDIA_METHODS:
        # Чек пересылаем по file_id Telegram; текст становится подписью (до 1024 символов).
        payload[notification.media_type] = notification.media_file_id
        payload["caption"] = notification.text
    else:
        payload["text"] = notification.text
        payload["link_preview_options"] = {"is_disabled": True}
    if notification.buttons:
        payload["reply_markup"] = {"inline_keyboard": notification.buttons}
    return payload
