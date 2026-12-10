"""Предоплата в чате с ботом (раздел 3.5).

Клиент: [Я оплатил] → бот просит чек → клиент присылает фото или файл → «проверка оплаты».
Барбер: под чеком [Деньги пришли] / [Не пришли].

Каждое нажатие проверяется заново: клиент находит только свои записи, барбер — только
записи своего кабинета. Повторное нажатие ничего не меняет.
"""

from __future__ import annotations

import uuid

from django.db import transaction

from apps.booking.models import Appointment, AppointmentStatus
from apps.booking.payments import confirm_prepayment, ensure_can_pay, reject_prepayment, submit_receipt
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile

from .barber_actions import own_appointment
from .flows import bot_user
from .replies import Reply
from .texts import t

RECEIPT_ACTION_PREFIX = "receipt:"

# Коды ошибок сервиса → тексты бота.
_ERROR_TEXTS = {
    "hold_expired": "hold_expired_reply",
    "not_awaiting_payment": "not_awaiting_payment",
    "receipt_already_sent": "receipt_already_sent",
    "payment_already_decided": "payment_already_decided",
}


# --- Клиент ----------------------------------------------------------------------------


@transaction.atomic
def handle_pay_claim(profile: BotUserProfile, appointment_id: str) -> list[Reply]:
    """Клиент нажал [Я оплатил]: следующее фото или файл в чате — чек этой записи."""
    user = bot_user(profile)
    appointment = client_appointment(user, appointment_id)
    if appointment is None:
        return [Reply(t("appointment_not_found", user.language))]
    try:
        ensure_can_pay(appointment)
    except DomainError as error:
        return [Reply(t(_ERROR_TEXTS.get(error.error_code, "not_awaiting_payment"), user.language))]
    start_waiting_for_receipt(user, appointment)
    return [Reply(t("send_receipt", user.language))]


def start_waiting_for_receipt(user: TelegramUser, appointment: Appointment) -> None:
    user.pending_action = RECEIPT_ACTION_PREFIX + str(appointment.id)
    user.save(update_fields=["pending_action", "updated_at"])


@transaction.atomic
def handle_receipt(profile: BotUserProfile, receipt_ref: str) -> list[Reply]:
    """Клиент прислал фото или файл. Это чек, если он нажимал «Я оплатил» или у него
    ровно одна бронь, которая ждёт оплату (частый случай: чек присылают сразу, без кнопки)."""
    user = bot_user(profile)
    lang = user.language
    appointment = _receipt_target(user)
    if appointment is None:
        return [Reply(t("use_buttons", lang))]
    if user.pending_action.startswith(RECEIPT_ACTION_PREFIX):
        user.pending_action = ""
        user.save(update_fields=["pending_action", "updated_at"])
    try:
        with tenant.tenant_context(appointment.workspace_id):
            submit_receipt(appointment, receipt_ref, actor_telegram_id=user.telegram_id)
    except DomainError as error:
        return [Reply(t(_ERROR_TEXTS.get(error.error_code, "not_awaiting_payment"), lang))]
    return [Reply(t("receipt_accepted", lang))]


def _receipt_target(user: TelegramUser) -> Appointment | None:
    if user.pending_action.startswith(RECEIPT_ACTION_PREFIX):
        return client_appointment(user, user.pending_action.removeprefix(RECEIPT_ACTION_PREFIX))
    with tenant.own_records_context(user.id):
        awaiting = list(
            Appointment.all_tenants.filter(
                client__telegram_user=user, status=AppointmentStatus.AWAITING_PAYMENT
            ).values_list("id", flat=True)[:2]
        )
    return client_appointment(user, str(awaiting[0])) if len(awaiting) == 1 else None


def client_appointment(user: TelegramUser, appointment_id: str) -> Appointment | None:
    """Запись этого клиента у любого барбера; чужая или несуществующая — None."""
    try:
        parsed = uuid.UUID(appointment_id)
    except ValueError:
        return None
    with tenant.own_records_context(user.id):
        workspace_id = Appointment.all_tenants.filter(pk=parsed).values_list("workspace_id", flat=True).first()
    if workspace_id is None:
        return None
    with tenant.tenant_context(workspace_id):
        appointment = Appointment.objects.select_related("client").filter(pk=parsed).first()
    if appointment is None or appointment.client.telegram_user_id != user.id:
        return None
    return appointment


# --- Барбер ------------------------------------------------------------------------------


@transaction.atomic
def handle_payment_decision(profile: BotUserProfile, appointment_id: str, arrived: bool) -> list[Reply]:
    user = bot_user(profile)
    lang = user.language
    found = own_appointment(user, appointment_id)
    if isinstance(found, Reply):
        return [found]
    workspace, appointment = found
    try:
        with tenant.tenant_context(workspace.id):
            if arrived:
                confirm_prepayment(appointment, actor_telegram_id=user.telegram_id)
            else:
                reject_prepayment(appointment, actor_telegram_id=user.telegram_id)
    except DomainError as error:
        return [Reply(t(_ERROR_TEXTS.get(error.error_code, "payment_already_decided"), lang))]
    return [Reply(t("payment_confirmed_by_you" if arrived else "payment_rejected_by_you", lang))]
