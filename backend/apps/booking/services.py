"""Создание, перенос и отмена записей (разделы 3.4, 3.6, 4 спецификации).

Целостность держится на трёх уровнях:
1. Блокировка расписания барбера (SELECT ... FOR UPDATE строки Workspace): создание,
   перенос записей и изменение графика одного барбера идут строго по очереди.
2. Повторная проверка времени тем же движком, что показывает свободные слоты.
3. Ограничение базы appointment_no_overlap — последняя линия обороны.

Все функции вызываются внутри контекста workspace барбера (tenant_context / BarberScopedMixin).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.catalog import promos
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core.exceptions import DomainError
from apps.finance.models import MoneyKind, MoneyMethod
from apps.finance.services import prepaid_amount, record_once
from apps.notifications import appointments as notify
from apps.schedule.models import TimeOff, WorkPattern
from apps.workspaces import link_stats
from apps.workspaces.models import BookingSettings, LinkEventKind, Workspace

from . import payments
from .availability import BookingWindow, Schedule, ServiceTiming, WorkDay, free_starts
from .models import (
    CHANGEABLE_STATUSES,
    SLOT_HOLDING_STATUSES,
    Appointment,
    AppointmentEvent,
    AppointmentEventType,
    AppointmentStatus,
    ClientReply,
    Party,
    PaymentMethod,
)

# Правила клиента (раздел 3.6): перенос — не позднее чем за 12 часов, отмена — за 24 часа.
CLIENT_RESCHEDULE_DEADLINE = timedelta(hours=12)
CLIENT_CANCEL_DEADLINE = timedelta(hours=24)
# Решение D19: клиент может перенести каждую запись только один раз; барбер — без ограничений.
CLIENT_RESCHEDULE_LIMIT = 1
# Барбер записывает вручную на любое время, но с точностью до 5 минут.
BARBER_START_STEP_MIN = 5


# --- Загрузка расписания ---------------------------------------------------------------


def lock_schedule(workspace_id: UUID) -> Workspace:
    """Заблокировать расписание барбера до конца транзакции."""
    return Workspace.objects.select_for_update().get(pk=workspace_id)


def load_schedule(
    workspace: Workspace, first_day: date, last_day: date, exclude: Appointment | None = None
) -> Schedule:
    tz = ZoneInfo(workspace.timezone)
    week = {
        pattern.weekday: WorkDay(pattern.start_time, pattern.end_time, pattern.break_start, pattern.break_end)
        for pattern in WorkPattern.objects.all()
    }
    days_off = list(
        TimeOff.objects.filter(ends_on__gte=first_day, starts_on__lte=last_day).values_list("starts_on", "ends_on")
    )
    # Берём с запасом в сутки с каждой стороны: буферы могут выходить за границы дня.
    range_start = datetime.combine(first_day - timedelta(days=1), time.min, tzinfo=tz)
    range_end = datetime.combine(last_day + timedelta(days=2), time.min, tzinfo=tz)
    taken = Appointment.objects.filter(
        status__in=SLOT_HOLDING_STATUSES, blocked_to__gt=range_start, blocked_from__lt=range_end
    )
    if exclude is not None:
        taken = taken.exclude(pk=exclude.pk)
    busy = list(taken.values_list("blocked_from", "blocked_to"))
    return Schedule(timezone=tz, week=week, days_off=days_off, busy=busy)


def booking_window() -> BookingWindow:
    settings = BookingSettings.objects.get()
    return BookingWindow(settings.slot_step_min, settings.min_lead_min, settings.max_advance_days)


def timing_of(service: Service) -> ServiceTiming:
    return ServiceTiming(service.duration_min, service.buffer_before_min, service.buffer_after_min)


def timing_of_appointment(appointment: Appointment) -> ServiceTiming:
    """Длительность и буферы самой записи (услуга могла измениться после записи)."""
    buffer_before = (appointment.start_at - appointment.blocked_from) // timedelta(minutes=1)
    buffer_after = (appointment.blocked_to - appointment.end_at) // timedelta(minutes=1)
    return ServiceTiming(appointment.duration_min, buffer_before, buffer_after)


def client_free_starts(workspace: Workspace, service: Service, days: list[date]) -> dict[date, list[datetime]]:
    """Свободное время для клиента по дням (GET availability)."""
    schedule = load_schedule(workspace, days[0], days[-1])
    window, timing, now = booking_window(), timing_of(service), timezone.now()
    return {day: free_starts(schedule, timing, window, day, now) for day in days}


# --- Создание, перенос, отмена ------------------------------------------------------


def create_appointment(
    *,
    workspace: Workspace,
    client: Client,
    service: Service,
    start_at: datetime,
    by: Party,
    actor_telegram_id: int | None,
    promo_code: str = "",
) -> Appointment:
    if service.archived_at is not None or not service.is_active:
        raise DomainError("service_unavailable", "Эта услуга сейчас недоступна для записи")
    timing = timing_of(service)
    with transaction.atomic():
        lock_schedule(workspace.id)
        _ensure_start_allowed(workspace, timing, start_at, by, exclude=None)
        visit_start, visit_end = timing.visit(start_at)
        blocked_from, blocked_to = timing.blocked(start_at)
        # Предоплата — только когда записывается сам клиент, у барбера тариф 2 и указана карта (3.5, п. 8).
        prepayment = payments.prepayment_for(service) if by == Party.CLIENT and workspace.has_prepayment else None
        visit_day = visit_start.astimezone(ZoneInfo(workspace.timezone)).date()
        promo, discount = promos.best(service, visit_day, promo_code, client.id)
        price = service.price - discount
        if prepayment is not None:
            prepayment = min(prepayment, price) or None  # предоплата не больше цены со скидкой
        appointment = Appointment(
            client=client,
            service=service,
            service_name=service.name,
            price=price,
            discount=discount,
            promo=promo,
            duration_min=service.duration_min,
            start_at=visit_start,
            end_at=visit_end,
            blocked_from=blocked_from,
            blocked_to=blocked_to,
            status=AppointmentStatus.AWAITING_PAYMENT if prepayment else AppointmentStatus.CONFIRMED,
            prepayment_amount=prepayment,
            hold_expires_at=timezone.now() + payments.hold_until(workspace) if prepayment else None,
            created_by=by,
        )
        _save_without_overlap(appointment)
        _log(appointment, AppointmentEventType.CREATED, by, actor_telegram_id, to_status=appointment.status)
        notify.appointment_created(appointment, workspace, by)
        if by == Party.CLIENT and actor_telegram_id is not None:
            visitor = link_stats.visitor_key("tg", actor_telegram_id)
            link_stats.record(LinkEventKind.BOOKED, visitor, workspace=workspace)
    return appointment


def reschedule_appointment(
    appointment: Appointment, new_start: datetime, *, by: Party, actor_telegram_id: int | None
) -> Appointment:
    with transaction.atomic():
        lock_schedule(appointment.workspace_id)
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)  # свежая версия
        _ensure_changeable(appointment)
        if by == Party.CLIENT and timezone.now() > appointment.start_at - CLIENT_RESCHEDULE_DEADLINE:
            raise DomainError(
                "reschedule_too_late", "Перенести запись можно не позднее чем за 12 часов. Свяжитесь с мастером."
            )
        if by == Party.CLIENT and appointment.client_reschedule_count >= CLIENT_RESCHEDULE_LIMIT:
            raise DomainError(
                "reschedule_limit", "Запись уже переносилась. Чтобы перенести ещё раз, свяжитесь с мастером."
            )
        timing = timing_of_appointment(appointment)
        workspace = Workspace.objects.get(pk=appointment.workspace_id)
        _ensure_start_allowed(workspace, timing, new_start, by, exclude=appointment)

        old_start = appointment.start_at
        appointment.start_at, appointment.end_at = timing.visit(new_start)
        appointment.blocked_from, appointment.blocked_to = timing.blocked(new_start)
        appointment.version += 1
        if by == Party.CLIENT:
            appointment.client_reschedule_count += 1  # перенос барбером попытку клиента не расходует
        _save_without_overlap(appointment)
        _log(
            appointment,
            AppointmentEventType.RESCHEDULED,
            by,
            actor_telegram_id,
            old_start_at=old_start,
            new_start_at=appointment.start_at,
        )
        notify.appointment_rescheduled(appointment, workspace, old_start, by)
    return appointment


def cancel_appointment(
    appointment: Appointment, *, by: Party, reason: str, actor_telegram_id: int | None
) -> Appointment:
    reason = reason.strip()
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        _ensure_changeable(appointment)
        if by == Party.CLIENT and timezone.now() > appointment.start_at - CLIENT_CANCEL_DEADLINE:
            raise DomainError(
                "cancel_too_late", "Отменить запись можно не позднее чем за 24 часа. Свяжитесь с мастером."
            )
        if by == Party.BARBER and not reason:
            raise DomainError("reason_required", "Укажите причину отмены — её получит клиент")
        previous_status = appointment.status
        appointment.status = AppointmentStatus.CANCELLED
        appointment.cancelled_by = by
        appointment.cancel_reason = reason
        appointment.cancelled_at = timezone.now()
        appointment.version += 1
        appointment.save()
        _log(
            appointment,
            AppointmentEventType.CANCELLED,
            by,
            actor_telegram_id,
            from_status=previous_status,
            to_status=appointment.status,
            reason=reason,
        )
        notify.appointment_cancelled(appointment, Workspace.objects.get(pk=appointment.workspace_id), by)
    return appointment


def mark_attendance(
    appointment: Appointment, *, came: bool, payment_method: str = "", actor_telegram_id: int | None
) -> Appointment:
    """Барбер отметил, пришёл ли клиент (раздел 3.8): «завершена» с оплатой или «неявка».

    Отметить можно только подтверждённую запись и только после её начала.
    Повторное нажатие кнопки ничего не меняет (ошибка already_marked).
    """
    if came and payment_method not in PaymentMethod.values:
        raise DomainError("payment_method_required", "Укажите способ оплаты")
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status in (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW):
            raise DomainError("already_marked", "Эта запись уже отмечена")
        if appointment.status != AppointmentStatus.CONFIRMED:
            raise DomainError("not_markable", "Эту запись нельзя отметить")
        if timezone.now() < appointment.start_at:
            raise DomainError("mark_too_early", "Отметить приход можно после начала записи")
        previous_status = appointment.status
        appointment.status = AppointmentStatus.COMPLETED if came else AppointmentStatus.NO_SHOW
        appointment.payment_method = payment_method if came else ""
        appointment.attendance_marked_at = timezone.now()
        appointment.version += 1
        appointment.save()
        if came:
            # В доходы — цена на момент записи минус внесённая предоплата (раздел 3.8).
            method = MoneyMethod.CASH if payment_method == PaymentMethod.CASH else MoneyMethod.CARD
            amount = appointment.price - prepaid_amount(appointment)
            record_once(appointment, MoneyKind.PAYMENT, method, amount, appointment.attendance_marked_at)
        _log(
            appointment,
            AppointmentEventType.ATTENDANCE_MARKED,
            Party.BARBER,
            actor_telegram_id,
            from_status=previous_status,
            to_status=appointment.status,
        )
        notify.attendance_marked(appointment, Workspace.objects.get(pk=appointment.workspace_id))
    return appointment


def client_can_reschedule(appointment: Appointment) -> bool:
    """Может ли клиент сам перенести запись прямо сейчас (D19: один раз, не позже чем за 12 ч)."""
    return (
        appointment.status in CHANGEABLE_STATUSES
        and appointment.client_reschedule_count < CLIENT_RESCHEDULE_LIMIT
        and timezone.now() <= appointment.start_at - CLIENT_RESCHEDULE_DEADLINE
    )


def record_client_reply(appointment: Appointment, *, coming: bool, actor_telegram_id: int | None) -> Appointment:
    """Клиент ответил на «Получится прийти?» (D37). Запись не отменяется и не переносится:
    «Не смогу» — только сигнал барберу, решение за ним. Ответить можно один раз."""
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status != AppointmentStatus.CONFIRMED or appointment.start_at <= timezone.now():
            raise DomainError("not_active", "Эта запись уже неактуальна")
        if appointment.client_reply:
            raise DomainError("already_replied", "Вы уже ответили")
        appointment.client_reply = ClientReply.COMING if coming else ClientReply.CANT_COME
        appointment.client_replied_at = timezone.now()
        # version не увеличиваем: по ней строятся ключи отложенных напоминаний, а ответ их не меняет.
        appointment.save(update_fields=["client_reply", "client_replied_at", "updated_at"])
        _log(
            appointment,
            AppointmentEventType.CLIENT_REPLIED,
            Party.CLIENT,
            actor_telegram_id,
            reason=appointment.client_reply,
        )
        if not coming:
            notify.client_cant_come(appointment, Workspace.objects.get(pk=appointment.workspace_id))
    return appointment


# --- Проверки ------------------------------------------------------------------------


def _ensure_start_allowed(
    workspace: Workspace, timing: ServiceTiming, start_at: datetime, by: Party, exclude: Appointment | None
) -> None:
    tz = ZoneInfo(workspace.timezone)
    day = start_at.astimezone(tz).date()
    schedule = load_schedule(workspace, day, day, exclude=exclude)

    if by == Party.CLIENT:
        # Клиент может выбрать только то время, которое ему показал бы список свободных слотов.
        if start_at not in free_starts(schedule, timing, booking_window(), day, timezone.now()):
            raise DomainError("slot_unavailable", "Это время уже занято или недоступно. Выберите другое.", 409)
        return

    # Барбер записывает вручную: можно и вне рабочих часов, но не в прошлое,
    # не в выходной и не поверх другой записи.
    local_start = start_at.astimezone(tz)
    if start_at <= timezone.now():
        raise DomainError("start_in_past", "Нельзя записать на прошедшее время")
    if local_start.second or local_start.microsecond or local_start.minute % BARBER_START_STEP_MIN:
        raise DomainError("bad_start_time", "Время начала — с точностью до 5 минут")
    if schedule.is_day_off(day):
        raise DomainError("day_off", "Этот день отмечен как выходной")
    if not schedule.is_free(timing.blocked(start_at)):
        raise DomainError("slot_unavailable", "Это время пересекается с другой записью", 409)


def _ensure_changeable(appointment: Appointment) -> None:
    if appointment.status not in CHANGEABLE_STATUSES:
        raise DomainError("not_changeable", "Эту запись уже нельзя изменить")


def _save_without_overlap(appointment: Appointment) -> None:
    """Сохранить запись; если база нашла пересечение — понятная ошибка вместо 500."""
    try:
        with transaction.atomic():
            appointment.save()
    except IntegrityError as error:
        if "appointment_no_overlap" in str(error):
            raise DomainError("slot_unavailable", "Это время уже занято. Выберите другое.", 409) from error
        raise


def _log(
    appointment: Appointment,
    event: AppointmentEventType,
    actor: Party,
    actor_telegram_id: int | None,
    **fields: object,
) -> None:
    AppointmentEvent.objects.create(
        appointment=appointment, event=event, actor=actor, actor_telegram_id=actor_telegram_id, **fields
    )
    record_event(
        action=f"appointment.{event}",
        actor_telegram_id=actor_telegram_id,
        workspace_id=appointment.workspace_id,
        object_type="appointment",
        object_id=str(appointment.id),
        details={"by": actor, **fields},
    )


# --- Конфликты графика с записями (раздел 4.4) --------------------------------------


def upcoming_appointments() -> list[Appointment]:
    return list(
        Appointment.objects.filter(status__in=SLOT_HOLDING_STATUSES, start_at__gte=timezone.now()).select_related(
            "client"
        )
    )


def describe(appointments: list[Appointment], tz: ZoneInfo) -> list[dict[str, str]]:
    """Короткий список мешающих записей для сообщения об ошибке."""
    return [
        {
            "id": str(item.id),
            "start_at": item.start_at.astimezone(tz).isoformat(),
            "client": item.client.name,
            "service": item.service_name,
        }
        for item in appointments
    ]
