"""Предоплата переводом на карту барбера (раздел 3.5, только тариф 2).

Путь записи:
    ожидает оплаты ──чек от клиента──► проверка оплаты ──«Деньги пришли»──► подтверждена
          │                                   └──────────«Не пришли»──────► отменена
          └──20 минут без чека──► истекла (время освобождается)

Правила, принятые с владельцем:
- D21: «проверка оплаты» начинается, когда пришёл чек, а не по нажатию «Я оплатил»;
- D22: процент считается от цены и округляется до целого сума;
- двойное нажатие не создаёт двойной доход: строка записи блокируется, а операция
  «предоплата» по записи может быть в базе только одна.

Все функции работают внутри контекста workspace барбера (tenant_context).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.catalog.models import PrepaymentType, Service
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.finance.models import MoneyKind, MoneyMethod
from apps.finance.services import has_refund, prepaid_amount, record_once
from apps.notifications import appointments as notify
from apps.workspaces.models import Workspace

from .models import Appointment, AppointmentEvent, AppointmentEventType, AppointmentStatus, Party

PERCENT = Decimal(100)
RECEIPT_KINDS = ("photo", "document")


def prepayment_for(service: Service) -> Decimal | None:
    """Сколько нужно внести заранее за эту услугу, или None — предоплата не нужна."""
    value = service.prepayment_value
    if service.prepayment_type == PrepaymentType.NONE or value is None:
        return None
    if service.prepayment_type == PrepaymentType.FIXED:
        return min(value, service.price)
    amount = (service.price * value / PERCENT).quantize(Decimal(1), rounding=ROUND_HALF_UP)  # D22
    return amount if amount > 0 else None


def hold_until(workspace: Workspace) -> timedelta:
    return timedelta(minutes=workspace.payment_window_min)


# --- Клиент: чек ------------------------------------------------------------------------


def ensure_can_pay(appointment: Appointment) -> None:
    """Клиент нажал «Я оплатил»: проверить, что бронь ещё ждёт оплату."""
    if appointment.status == AppointmentStatus.PAYMENT_REVIEW:
        raise DomainError("receipt_already_sent", "Чек уже отправлен — мастер проверяет оплату")
    if appointment.status != AppointmentStatus.AWAITING_PAYMENT:
        raise DomainError("not_awaiting_payment", "Эта запись не ждёт оплату")
    if appointment.hold_expires_at and appointment.hold_expires_at <= timezone.now():
        raise DomainError("hold_expired", "Время на оплату истекло. Запишитесь заново.")


def submit_receipt(appointment: Appointment, receipt_ref: str, *, actor_telegram_id: int) -> Appointment:
    """Клиент прислал чек (фото или файл) — запись переходит в «проверка оплаты» (D21).

    Строка блокируется: чек и истечение брони не могут сработать одновременно.
    """
    kind, _, file_id = receipt_ref.partition(":")
    if kind not in RECEIPT_KINDS or not file_id:
        raise DomainError("bad_receipt", "Пришлите чек фото или файлом")
    with transaction.atomic():
        appointment = (
            Appointment.objects.select_related("client").select_for_update(of=("self",)).get(pk=appointment.pk)
        )
        ensure_can_pay(appointment)
        appointment.status = AppointmentStatus.PAYMENT_REVIEW
        appointment.payment_claimed_at = timezone.now()
        appointment.receipt_file_ref = receipt_ref
        appointment.version += 1
        appointment.save()
        _log(
            appointment,
            AppointmentEventType.RECEIPT_SENT,
            Party.CLIENT,
            actor_telegram_id,
            AppointmentStatus.AWAITING_PAYMENT,
        )
        notify.receipt_received(appointment, _workspace(appointment))
    return appointment


# --- Барбер: решение по оплате ------------------------------------------------------


def confirm_prepayment(appointment: Appointment, *, actor_telegram_id: int | None) -> Appointment:
    """«Деньги пришли»: запись подтверждена, предоплата — в доходы (один раз)."""
    with transaction.atomic():
        appointment = (
            Appointment.objects.select_related("client").select_for_update(of=("self",)).get(pk=appointment.pk)
        )
        if appointment.status != AppointmentStatus.PAYMENT_REVIEW:
            raise DomainError("payment_already_decided", "По этой оплате уже принято решение")
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.version += 1
        appointment.save()
        if appointment.prepayment_amount:
            record_once(
                appointment,
                MoneyKind.PREPAYMENT,
                MoneyMethod.CARD_TRANSFER,
                appointment.prepayment_amount,
                timezone.now(),
            )
        _log(
            appointment,
            AppointmentEventType.PAYMENT_CONFIRMED,
            Party.BARBER,
            actor_telegram_id,
            AppointmentStatus.PAYMENT_REVIEW,
        )
        notify.prepayment_confirmed(appointment, _workspace(appointment))
    return appointment


def reject_prepayment(appointment: Appointment, *, actor_telegram_id: int | None) -> Appointment:
    """«Не пришли»: запись отменена с причиной «оплата не получена» на языке клиента."""
    from .services import cancel_appointment  # обычная отмена барбером: события, уведомление, освобождение времени

    with transaction.atomic():
        locked = (
            Appointment.objects.select_related("client__telegram_user")
            .select_for_update(of=("self",))
            .get(pk=appointment.pk)
        )
        if locked.status != AppointmentStatus.PAYMENT_REVIEW:
            raise DomainError("payment_already_decided", "По этой оплате уже принято решение")
        client_user = locked.client.telegram_user
        reason = notify.payment_not_received_reason(client_user.language if client_user else "ru")
        return cancel_appointment(locked, by=Party.BARBER, reason=reason, actor_telegram_id=actor_telegram_id)


def mark_refunded(appointment: Appointment, *, actor_telegram_id: int | None) -> Appointment:
    """«Вернул предоплату» (раздел 3.8, п. 5): для отменённых записей и неявок, один раз."""
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status not in (AppointmentStatus.CANCELLED, AppointmentStatus.NO_SHOW):
            raise DomainError("refund_not_allowed", "Возврат отмечают для отменённых записей и неявок")
        paid = prepaid_amount(appointment)
        if not paid:
            raise DomainError("no_prepayment", "По этой записи предоплаты не было")
        if has_refund(appointment):
            raise DomainError("already_refunded", "Возврат уже отмечен")
        record_once(appointment, MoneyKind.REFUND, MoneyMethod.CARD_TRANSFER, paid, timezone.now())
        _log(appointment, AppointmentEventType.REFUNDED, Party.BARBER, actor_telegram_id, appointment.status)
    return appointment


# --- Система: истечение брони ------------------------------------------------------------


def expire_holds() -> int:
    """Перевести в «истекла» брони, которые не оплатили вовремя. Вызывает воркер раз в 30 секунд.

    Таблица записей под RLS, поэтому идём по кабинетам, где сейчас что-то ждёт оплату.
    Занятые строки пропускаем (SKIP LOCKED): их прямо сейчас обрабатывает чек клиента.
    """
    expired = 0
    for workspace in Workspace.objects.all():
        with tenant.tenant_context(workspace.id):
            due = list(
                Appointment.objects.select_related("client")
                .select_for_update(skip_locked=True, of=("self",))
                .filter(status=AppointmentStatus.AWAITING_PAYMENT, hold_expires_at__lte=timezone.now())
            )
            for appointment in due:
                appointment.status = AppointmentStatus.EXPIRED
                appointment.cancelled_by = Party.SYSTEM
                appointment.cancelled_at = timezone.now()
                appointment.version += 1
                appointment.save()
                _log(appointment, AppointmentEventType.EXPIRED, Party.SYSTEM, None, AppointmentStatus.AWAITING_PAYMENT)
                notify.hold_expired(appointment, workspace)
                expired += 1
    return expired


# --- Вспомогательное --------------------------------------------------------------------


def _workspace(appointment: Appointment) -> Workspace:
    return Workspace.objects.select_related("owner", "plan").get(pk=appointment.workspace_id)


def _log(
    appointment: Appointment,
    event: AppointmentEventType,
    actor: Party,
    actor_telegram_id: int | None,
    from_status: str,
) -> None:
    AppointmentEvent.objects.create(
        appointment=appointment,
        event=event,
        actor=actor,
        actor_telegram_id=actor_telegram_id,
        from_status=from_status,
        to_status=appointment.status,
    )
    record_event(
        action=f"appointment.{event}",
        actor_telegram_id=actor_telegram_id,
        workspace_id=appointment.workspace_id,
        object_type="appointment",
        object_id=str(appointment.id),
        details={"by": actor, "from_status": from_status, "to_status": appointment.status},
    )
