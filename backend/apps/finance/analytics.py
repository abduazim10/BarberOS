"""Финансы и метрики барбера за период (раздел 5.2 спецификации).

Период — даты «с» и «по» включительно по часам барбера. Все суммы — в валюте барбера (UZS).

| Метрика            | Как считается                                                                 |
|--------------------|-------------------------------------------------------------------------------|
| Доход              | предоплаты + оплаты визитов, у которых момент операции попал в период         |
| Возвраты           | отмеченные возвраты в периоде: сумма и число клиентов                          |
| Расходы            | расходы с датой в периоде                                                      |
| Прибыль            | доход − возвраты − расходы                                                     |
| Записи по статусам | записи, которые начинаются в периоде                                           |
| Средний чек        | деньги по завершённым в периоде записям / число этих записей                  |
| Новые клиенты      | первый завершённый визит к этому барберу — в периоде                           |
| Повторные клиенты  | завершённый визит в периоде, а первый визит был раньше                         |
| Загрузка           | минуты записей, которые занимают время / рабочие минуты по текущему графику (D28) |
| Популярные услуги  | топ по числу завершённых записей и по деньгам за них                           |

Вызывается внутри контекста workspace барбера (RLS): все запросы видят только его данные.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import Min, Sum

from apps.booking.models import SLOT_HOLDING_STATUSES, Appointment, AppointmentStatus, Party
from apps.schedule.models import TimeOff, WorkPattern
from apps.workspaces import link_stats
from apps.workspaces.models import Workspace

from .models import Expense, MoneyEntry, MoneyKind

TOP_SERVICES = 5
ZERO = Decimal(0)


@dataclass(frozen=True)
class Period:
    first_day: date
    last_day: date
    tz: ZoneInfo

    @property
    def start(self) -> datetime:
        return datetime.combine(self.first_day, time.min, tzinfo=self.tz)

    @property
    def end(self) -> datetime:
        """Начало дня после последнего — граница не включается."""
        return datetime.combine(self.last_day + timedelta(days=1), time.min, tzinfo=self.tz)

    def days(self) -> list[date]:
        return [self.first_day + timedelta(days=offset) for offset in range((self.last_day - self.first_day).days + 1)]


def compute(workspace: Workspace, first_day: date, last_day: date) -> dict[str, Any]:
    period = Period(first_day, last_day, ZoneInfo(workspace.timezone))
    money = _money(period)
    appointments = list(
        Appointment.objects.filter(start_at__gte=period.start, start_at__lt=period.end).select_related("client")
    )
    completed = [item for item in appointments if item.status == AppointmentStatus.COMPLETED]
    money_by_appointment = _money_by_appointment(completed)
    return {
        "period": {"date_from": first_day.isoformat(), "date_to": last_day.isoformat()},
        **money,
        "appointments": _status_counts(appointments),
        "average_check": _average_check(completed, money_by_appointment),
        # Скидки и промокоды завершённых визитов — недополученный доход (D58).
        "discounts": _money_str(sum((item.discount for item in completed), ZERO)),
        "clients": _clients(period, completed),
        "load": _load(period),
        "top_services": _top_services(completed, money_by_appointment),
        "link": link_stats.counts(first_day, last_day, workspace=workspace),
    }


# --- Деньги ----------------------------------------------------------------------------------


def _money(period: Period) -> dict[str, Any]:
    entries = MoneyEntry.objects.filter(occurred_at__gte=period.start, occurred_at__lt=period.end)
    sums = {
        kind: entries.filter(kind=kind).aggregate(total=Sum("amount"))["total"] or ZERO
        for kind in (MoneyKind.PREPAYMENT, MoneyKind.PAYMENT, MoneyKind.REFUND)
    }
    refund_clients = entries.filter(kind=MoneyKind.REFUND).values("appointment__client_id").distinct().count()
    expenses = (
        Expense.objects.filter(occurred_on__gte=period.first_day, occurred_on__lte=period.last_day).aggregate(
            total=Sum("amount")
        )["total"]
        or ZERO
    )
    income = sums[MoneyKind.PREPAYMENT] + sums[MoneyKind.PAYMENT]
    return {
        "income": _money_str(income),
        "income_prepayments": _money_str(sums[MoneyKind.PREPAYMENT]),
        "income_payments": _money_str(sums[MoneyKind.PAYMENT]),
        "refunds": {"amount": _money_str(sums[MoneyKind.REFUND]), "clients": refund_clients},
        "expenses": _money_str(expenses),
        "profit": _money_str(income - sums[MoneyKind.REFUND] - expenses),
    }


def _money_by_appointment(appointments: list[Appointment]) -> dict[object, Decimal]:
    """Деньги, полученные по каждой записи (предоплата + оплата визита)."""
    totals: dict[object, Decimal] = defaultdict(lambda: ZERO)
    rows = MoneyEntry.objects.filter(
        appointment_id__in=[item.id for item in appointments], kind__in=[MoneyKind.PREPAYMENT, MoneyKind.PAYMENT]
    ).values_list("appointment_id", "amount")
    for appointment_id, amount in rows:
        totals[appointment_id] += amount
    return totals


# --- Записи и клиенты ---------------------------------------------------------------------


def _status_counts(appointments: list[Appointment]) -> dict[str, int]:
    counts = {
        "total": len(appointments),
        "completed": 0,
        "no_show": 0,
        "cancelled_by_client": 0,
        "cancelled_by_barber": 0,
        "expired": 0,
        "upcoming": 0,  # подтверждены или ждут оплату, визит ещё не отмечен
    }
    for item in appointments:
        if item.status == AppointmentStatus.COMPLETED:
            counts["completed"] += 1
        elif item.status == AppointmentStatus.NO_SHOW:
            counts["no_show"] += 1
        elif item.status == AppointmentStatus.EXPIRED:
            counts["expired"] += 1
        elif item.status == AppointmentStatus.CANCELLED:
            counts["cancelled_by_client" if item.cancelled_by == Party.CLIENT else "cancelled_by_barber"] += 1
        else:
            counts["upcoming"] += 1
    return counts


def _average_check(completed: list[Appointment], money: dict[object, Decimal]) -> str:
    if not completed:
        return _money_str(ZERO)
    total = sum((money[item.id] for item in completed), ZERO)
    return _money_str(total / len(completed))


def _clients(period: Period, completed: list[Appointment]) -> dict[str, int]:
    """Новые — первый завершённый визит в периоде; повторные — первый визит был раньше."""
    visitors = {item.client_id for item in completed}
    first_visits = dict(
        Appointment.objects.filter(client_id__in=visitors, status=AppointmentStatus.COMPLETED)
        .values("client_id")
        .annotate(first=Min("start_at"))
        .values_list("client_id", "first")
    )
    new = sum(1 for client_id in visitors if first_visits[client_id] >= period.start)
    return {"new": new, "returning": len(visitors) - new}


# --- Загрузка ------------------------------------------------------------------------------


def _load(period: Period) -> dict[str, Any]:
    """Доля рабочего времени, занятого записями. График — текущий (истории графика нет, D28)."""
    week = {pattern.weekday: pattern for pattern in WorkPattern.objects.all()}
    days_off = list(
        TimeOff.objects.filter(ends_on__gte=period.first_day, starts_on__lte=period.last_day).values_list(
            "starts_on", "ends_on"
        )
    )
    working_minutes = 0
    for day in period.days():
        pattern = week.get(day.weekday())
        if pattern is None or any(first <= day <= last for first, last in days_off):
            continue
        working_minutes += _minutes_between(pattern.start_time, pattern.end_time)
        if pattern.break_start and pattern.break_end:
            working_minutes -= _minutes_between(pattern.break_start, pattern.break_end)

    booked_minutes = 0
    for start_at, end_at in Appointment.objects.filter(
        status__in=SLOT_HOLDING_STATUSES, end_at__gt=period.start, start_at__lt=period.end
    ).values_list("start_at", "end_at"):
        overlap = min(end_at, period.end) - max(start_at, period.start)
        booked_minutes += int(overlap.total_seconds() // 60)

    # Половины округляем вверх (12,5% → 13%), а не к чётному, как делает round() в Python.
    percent = (
        int((Decimal(booked_minutes * 100) / working_minutes).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        if working_minutes
        else 0
    )
    return {"booked_minutes": booked_minutes, "working_minutes": working_minutes, "percent": percent}


def _minutes_between(first: time, second: time) -> int:
    return (second.hour * 60 + second.minute) - (first.hour * 60 + first.minute)


# --- Услуги -------------------------------------------------------------------------------------


def _top_services(completed: list[Appointment], money: dict[object, Decimal]) -> dict[str, list[dict[str, Any]]]:
    stats: dict[object, dict[str, Any]] = {}
    for item in completed:
        entry = stats.setdefault(
            item.service_id,
            {"service_id": str(item.service_id), "name": item.service_name, "count": 0, "revenue": ZERO},
        )
        entry["name"] = item.service_name  # последнее название на момент записи
        entry["count"] += 1
        entry["revenue"] += money[item.id]
    rows = list(stats.values())
    by_count = sorted(rows, key=lambda row: (-row["count"], -row["revenue"], row["name"]))[:TOP_SERVICES]
    by_revenue = sorted(rows, key=lambda row: (-row["revenue"], -row["count"], row["name"]))[:TOP_SERVICES]
    return {
        "by_count": [_service_row(row) for row in by_count],
        "by_revenue": [_service_row(row) for row in by_revenue],
    }


def _service_row(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "revenue": _money_str(row["revenue"])}


def _money_str(amount: Decimal) -> str:
    """Сумма до целого сума строкой — без ошибок округления в JSON."""
    return str(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))
