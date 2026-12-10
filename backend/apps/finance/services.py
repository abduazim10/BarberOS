"""Запись денежных операций. Вызывается из сервисов записи внутри их транзакции."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from django.db import IntegrityError, transaction

from apps.booking.models import Appointment

from .models import MoneyEntry, MoneyKind, MoneyMethod


def record_once(
    appointment: Appointment, kind: MoneyKind, method: MoneyMethod, amount: Decimal, occurred_at: datetime
) -> MoneyEntry | None:
    """Создать операцию по записи, если такой ещё нет. Повтор (двойное нажатие) ничего не создаёт."""
    if amount <= 0:
        return None
    try:
        with transaction.atomic():  # точка сохранения: дубль не ломает внешнюю транзакцию
            return MoneyEntry.objects.create(
                appointment=appointment, kind=kind, method=method, amount=amount, occurred_at=occurred_at
            )
    except IntegrityError:
        return None


def prepaid_amount(appointment: Appointment) -> Decimal:
    """Сколько клиент уже внёс предоплатой (0, если не вносил)."""
    entry = MoneyEntry.objects.filter(appointment=appointment, kind=MoneyKind.PREPAYMENT).first()
    return entry.amount if entry else Decimal(0)


def has_refund(appointment: Appointment) -> bool:
    return MoneyEntry.objects.filter(appointment=appointment, kind=MoneyKind.REFUND).exists()
