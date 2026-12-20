"""Зарплаты мастеров барбершопа (D57): сколько заработал за период, сколько выплачено, сколько к выплате.

Процент — от выручки мастера за период (оплаты и предоплаты минус возвраты), как в его «Финансах».
Фиксированная сумма — за месяц; за часть месяца — пропорционально дням.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import Sum

from apps.workspaces.models import PayType, Workspace

from .models import ExpenseCategory, ShopExpense

ZERO = Decimal("0")
WHOLE = Decimal("1")


def earned(workspace: Workspace, revenue: Decimal, first_day: date, last_day: date) -> Decimal:
    if workspace.pay_type == PayType.PERCENT:
        return (max(revenue, ZERO) * workspace.pay_value / 100).quantize(WHOLE, ROUND_HALF_UP)
    if workspace.pay_type == PayType.FIXED:
        # shortcut: ставка считается за все дни периода, даже до прихода и после ухода мастера;
        # учитывать даты работы, если владельцы попросят.
        total = ZERO
        day = first_day
        while day <= last_day:
            month_days = calendar.monthrange(day.year, day.month)[1]
            month_end = min(day.replace(day=month_days), last_day)
            total += workspace.pay_value * ((month_end - day).days + 1) / month_days
            day = month_end + timedelta(days=1)
        return total.quantize(WHOLE, ROUND_HALF_UP)
    return ZERO


def paid(workspace: Workspace, first_day: date, last_day: date) -> Decimal:
    return (
        ShopExpense.objects.filter(
            barber=workspace, category=ExpenseCategory.SALARY, occurred_on__gte=first_day, occurred_on__lte=last_day
        ).aggregate(total=Sum("amount"))["total"]
        or ZERO
    )


def pay_row(workspace: Workspace, revenue: Decimal, first_day: date, last_day: date) -> dict[str, Any]:
    owed = earned(workspace, revenue, first_day, last_day)
    done = paid(workspace, first_day, last_day)
    cents = Decimal("0.01")
    return {
        "type": workspace.pay_type,
        "value": str(workspace.pay_value),
        "earned": str(owed.quantize(cents)),
        "paid": str(done.quantize(cents)),
        "due": str(max(owed - done, ZERO).quantize(cents)),
    }
