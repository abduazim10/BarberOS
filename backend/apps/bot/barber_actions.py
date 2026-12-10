"""Кнопки барбера в чате с ботом (разделы 3.8 и 6 спецификации):

- под новой записью [Отменить] → бот просит причину → следующее сообщение барбера — причина;
- «Клиент пришёл?» [Да] → «Как клиент оплатил?» [Наличные] [Карта] → «завершена»;
  [Нет] → «неявка».

Каждое нажатие проверяется заново: запись ищется только среди записей ЭТОГО барбера
(контекст его workspace + RLS), поэтому подделанная кнопка с чужим ID ничего не даст.
Повторное нажатие ничего не меняет.
"""

from __future__ import annotations

import uuid

from django.db import transaction
from django.utils import timezone

from apps.booking.models import CHANGEABLE_STATUSES, Appointment, AppointmentStatus, Party, PaymentMethod
from apps.booking.services import cancel_appointment, mark_attendance
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.workspaces.models import Workspace, WorkspaceStatus

from . import callbacks
from .flows import bot_user
from .replies import Reply, callback
from .texts import t

CANCEL_ACTION_PREFIX = "cancel:"
MAX_REASON_LENGTH = 500


# --- Отмена записи с причиной ---------------------------------------------------------


@transaction.atomic
def handle_cancel_request(profile: BotUserProfile, appointment_id: str) -> list[Reply]:
    user = bot_user(profile)
    found = _own_appointment(user, appointment_id)
    if isinstance(found, Reply):
        return [found]
    _, appointment = found
    if appointment.status not in CHANGEABLE_STATUSES:
        return [Reply(t("cannot_cancel", user.language))]
    user.pending_action = CANCEL_ACTION_PREFIX + str(appointment.id)
    user.save(update_fields=["pending_action", "updated_at"])
    keep = [[callback(t("btn_keep_appointment", user.language), callbacks.KEEP_APPOINTMENT)]]
    return [Reply(t("ask_cancel_reason", user.language), buttons=keep)]


@transaction.atomic
def handle_keep(profile: BotUserProfile) -> list[Reply]:
    user = bot_user(profile)
    _clear_pending(user)
    return [Reply(t("appointment_kept", user.language))]


@transaction.atomic
def handle_text(profile: BotUserProfile, text: str) -> list[Reply]:
    """Обычное текстовое сообщение. Если барбер отменяет запись — это причина отмены."""
    user = bot_user(profile)
    lang = user.language
    if not user.pending_action.startswith(CANCEL_ACTION_PREFIX):
        return [Reply(t("use_buttons", lang))]
    reason = text.strip()[:MAX_REASON_LENGTH]
    if not reason:
        return [Reply(t("reason_too_short", lang))]

    appointment_id = user.pending_action.removeprefix(CANCEL_ACTION_PREFIX)
    _clear_pending(user)
    found = _own_appointment(user, appointment_id)
    if isinstance(found, Reply):
        return [found]
    workspace, appointment = found
    try:
        with tenant.tenant_context(workspace.id):
            cancel_appointment(appointment, by=Party.BARBER, reason=reason, actor_telegram_id=user.telegram_id)
    except DomainError:
        return [Reply(t("cannot_cancel", lang))]
    text_out = t("appointment_cancelled_by_you", lang)
    if appointment.client.telegram_user_id is not None:
        text_out = f"{text_out} {t('client_will_be_notified', lang)}"
    return [Reply(text_out)]


# --- «Клиент пришёл?» и оплата ----------------------------------------------------------


@transaction.atomic
def handle_attendance(profile: BotUserProfile, appointment_id: str, came: bool) -> list[Reply]:
    user = bot_user(profile)
    lang = user.language
    found = _own_appointment(user, appointment_id)
    if isinstance(found, Reply):
        return [found]
    workspace, appointment = found
    if came:
        # Сначала спрашиваем способ оплаты: запись завершается вместе с оплатой (раздел 3.8).
        error = _markable_error(appointment, lang)
        if error:
            return [error]
        buttons = [
            [
                callback(t("btn_cash", lang), callbacks.PAID_CASH + str(appointment.id)),
                callback(t("btn_card", lang), callbacks.PAID_CARD + str(appointment.id)),
            ]
        ]
        return [Reply(t("ask_payment", lang), buttons=buttons)]
    return _mark(user, workspace, appointment, came=False, payment_method="")


@transaction.atomic
def handle_payment(profile: BotUserProfile, appointment_id: str, payment_method: str) -> list[Reply]:
    user = bot_user(profile)
    found = _own_appointment(user, appointment_id)
    if isinstance(found, Reply):
        return [found]
    workspace, appointment = found
    return _mark(user, workspace, appointment, came=True, payment_method=payment_method)


def _mark(
    user: TelegramUser, workspace: Workspace, appointment: Appointment, *, came: bool, payment_method: str
) -> list[Reply]:
    lang = user.language
    try:
        with tenant.tenant_context(workspace.id):
            mark_attendance(appointment, came=came, payment_method=payment_method, actor_telegram_id=user.telegram_id)
    except DomainError as error:
        return [Reply(t(_ERROR_TEXTS.get(error.error_code, "already_marked"), lang))]
    if not came:
        return [Reply(t("marked_no_show", lang))]
    key = "marked_completed_cash" if payment_method == PaymentMethod.CASH else "marked_completed_card"
    return [Reply(t(key, lang))]


_ERROR_TEXTS = {"already_marked": "already_marked", "mark_too_early": "mark_too_early", "not_markable": "cannot_cancel"}


def _markable_error(appointment: Appointment, lang: str) -> Reply | None:
    """Быстрая проверка до вопроса об оплате, чтобы не спрашивать зря.
    Окончательная проверка — в mark_attendance, под блокировкой строки."""
    if appointment.status in (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW):
        return Reply(t("already_marked", lang))
    if appointment.status != AppointmentStatus.CONFIRMED:
        return Reply(t("appointment_not_found", lang))
    if timezone.now() < appointment.start_at:
        return Reply(t("mark_too_early", lang))
    return None


# --- Поиск записи барбера ----------------------------------------------------------------


def _own_appointment(user: TelegramUser, appointment_id: str) -> tuple[Workspace, Appointment] | Reply:
    """Запись из кабинета этого барбера или готовый ответ «не найдено» / «подписка остановлена»."""
    lang = user.language
    workspace = Workspace.objects.filter(owner=user).first()
    try:
        parsed_id = uuid.UUID(appointment_id)
    except ValueError:
        return Reply(t("appointment_not_found", lang))
    if workspace is None:
        return Reply(t("appointment_not_found", lang))
    if workspace.status == WorkspaceStatus.STOPPED:
        return Reply(t("barber_home_stopped", lang))
    with tenant.tenant_context(workspace.id):
        appointment = Appointment.objects.select_related("client").filter(pk=parsed_id).first()
    if appointment is None:
        return Reply(t("appointment_not_found", lang))
    return workspace, appointment


def _clear_pending(user: TelegramUser) -> None:
    if user.pending_action:
        user.pending_action = ""
        user.save(update_fields=["pending_action", "updated_at"])
