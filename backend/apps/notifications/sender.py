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
Напоминание, которое опоздало из-за простоя воркера, тоже снимается (D68).

Особые отправки (поле action, D39):
- карточка записи — картинка рисуется здесь же (cards.py), сообщение закрепляется в чате
  клиента, прежняя карточка той же записи открепляется;
- открепление карточки — после отмены или визита.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.booking.models import Appointment, AppointmentStatus
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace, WorkspaceStatus

from .cards import render_booking_card
from .models import Notification, NotificationAction, NotificationKind, NotificationStatus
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
            if _is_outdated_reminder(notification):
                _finish(notification, NotificationStatus.CANCELLED, "outdated")
                result.cancelled += 1
                continue
            if notification.action == NotificationAction.BOOKING_CARD:
                _deliver_booking_card(notification, transport, result)
            elif notification.action == NotificationAction.UNPIN_CARD:
                _unpin_booking_card(notification, transport, result)
            else:
                _deliver(notification, transport, result)
            if pause:
                time.sleep(pause)
    return result


def _is_outdated_reminder(notification: Notification) -> bool:
    """Воркер простаивал, и текст напоминания уже неправда: визит начался или «завтра» — это сегодня."""
    if notification.kind not in (NotificationKind.REMINDER_24H, NotificationKind.REMINDER_2H):
        return False
    if notification.appointment_id is None or notification.workspace_id is None:
        return False
    with tenant.tenant_context(notification.workspace_id):
        appointment = Appointment.objects.select_related("workspace").filter(pk=notification.appointment_id).first()
    if appointment is None:
        return False
    now = timezone.now()
    if notification.kind == NotificationKind.REMINDER_2H:
        return now >= appointment.start_at
    tz = ZoneInfo(appointment.workspace.timezone)
    return now.astimezone(tz).date() >= appointment.start_at.astimezone(tz).date()


def _deliver(notification: Notification, transport: TelegramTransport, result: BatchResult) -> None:
    _call(notification, transport, _method(notification), _payload(notification), result)


def _call(
    notification: Notification,
    transport: TelegramTransport,
    method: str,
    payload: dict[str, Any],
    result: BatchResult,
) -> dict[str, Any] | None:
    """Вызвать Bot API и записать итог в строку очереди. Возвращает ответ Telegram при успехе."""
    try:
        response = transport(method, payload)
    except OSError as error:  # сеть, таймаут
        _retry_later(notification, f"network: {type(error).__name__}", result)
        return None

    if response.get("ok"):
        _mark_sent(notification, result)
        return response
    _handle_error(notification, response, result)
    return None


def _mark_sent(notification: Notification, result: BatchResult) -> None:
    notification.status = NotificationStatus.SENT
    notification.sent_at = timezone.now()
    notification.attempts += 1
    notification.last_error = ""
    notification.save(update_fields=["status", "sent_at", "attempts", "last_error", "updated_at"])
    result.sent += 1


def _handle_error(notification: Notification, response: dict[str, Any], result: BatchResult) -> None:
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


# --- Карточка записи: отправить картинку и закрепить; открепить (D39) ---------------------


def _deliver_booking_card(notification: Notification, transport: TelegramTransport, result: BatchResult) -> None:
    with tenant.tenant_context(notification.workspace_id):  # type: ignore[arg-type]
        appointment = _card_appointment(notification)
        if appointment is None:
            # Запись успели отменить или перенести — эта карточка уже неактуальна.
            _finish(notification, NotificationStatus.CANCELLED, "appointment_changed")
            result.cancelled += 1
            return
        workspace = Workspace.objects.get(pk=appointment.workspace_id)
        image = render_booking_card(appointment, workspace, notification.recipient.language)
        payload = _payload(notification)
        payload.pop("text", None)
        payload.pop("link_preview_options", None)
        payload["photo"] = ("booking.jpg", image, "image/jpeg")
        payload["caption"] = notification.text
        response = _call(notification, transport, "sendPhoto", payload, result)
        if response is None:
            return
        message_id = int((response.get("result") or {}).get("message_id") or 0)
        previous = appointment.client_card_message_id
        Appointment.objects.filter(pk=appointment.pk).update(client_card_message_id=message_id or None)
    chat = {"chat_id": notification.chat_id}
    # Закреп — удобство, а не главное: если не вышло, карточка всё равно уже у клиента.
    if previous and previous != message_id:
        _try(transport, "unpinChatMessage", {**chat, "message_id": previous})
    if message_id:
        _try(transport, "pinChatMessage", {**chat, "message_id": message_id, "disable_notification": True})


def _card_appointment(notification: Notification) -> Appointment | None:
    """Запись для карточки: только подтверждённая и той же версии, что при постановке в очередь."""
    appointment = Appointment.objects.filter(pk=notification.appointment_id).first()
    if appointment is None or appointment.status != AppointmentStatus.CONFIRMED:
        return None
    expected = f"card:{appointment.id}:{appointment.version}"
    return appointment if notification.dedupe_key in (None, expected) else None


def _unpin_booking_card(notification: Notification, transport: TelegramTransport, result: BatchResult) -> None:
    with tenant.tenant_context(notification.workspace_id):  # type: ignore[arg-type]
        appointment = Appointment.objects.filter(pk=notification.appointment_id).first()
        message_id = appointment.client_card_message_id if appointment else None
        if appointment is None or not message_id:
            _mark_sent(notification, result)  # откреплять нечего
            return
        try:
            response = transport("unpinChatMessage", {"chat_id": notification.chat_id, "message_id": message_id})
        except OSError as error:
            _retry_later(notification, f"network: {type(error).__name__}", result)
            return
        # 400 — сообщение уже откреплено или удалено клиентом: цель всё равно достигнута.
        if response.get("ok") or int(response.get("error_code") or 0) == 400:
            Appointment.objects.filter(pk=appointment.pk).update(client_card_message_id=None)
            _mark_sent(notification, result)
        else:
            _handle_error(notification, response, result)


def _try(transport: TelegramTransport, method: str, payload: dict[str, Any]) -> None:
    """Необязательный вызов Bot API (закрепить, открепить): ошибку только пишем в лог."""
    try:
        response = transport(method, payload)
    except OSError:
        logger.warning("Telegram %s не выполнен: сбой сети", method)
        return
    if not response.get("ok"):
        logger.warning("Telegram %s не выполнен: %s", method, str(response.get("description", ""))[:200])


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
