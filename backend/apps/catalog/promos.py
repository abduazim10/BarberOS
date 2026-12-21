"""Скидки и промокоды (D58): какая скидка достаётся записи.

Скидка считается в момент записи от цены услуги и дня визита (по часам барбера) и
сохраняется в записи: цена записи уже со скидкой, а сама скидка — в appointment.discount,
чтобы в «Финансах» было видно, сколько недополучено.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Q

from apps.core.exceptions import DomainError

from .models import DiscountKind, Promo, Service

ZERO = Decimal("0")


def amount_of(promo: Promo, price: Decimal) -> Decimal:
    if promo.kind == DiscountKind.PERCENT:
        return (price * promo.value / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return min(promo.value, price)


def _running(service: Service, day: date):  # type: ignore[no-untyped-def]
    return Promo.objects.filter(
        Q(service__isnull=True) | Q(service=service),
        Q(starts_on__isnull=True) | Q(starts_on__lte=day),
        Q(ends_on__isnull=True) | Q(ends_on__gte=day),
        is_active=True,
    )


def best(service: Service, day: date, code: str = "", client_id: object = None) -> tuple[Promo | None, Decimal]:
    """Самая выгодная для клиента скидка. Неверный или уже использованный код — ошибка,
    чтобы клиент не записался, думая, что скидка есть."""
    from apps.booking.models import Appointment, AppointmentStatus

    candidates = list(_running(service, day).filter(code=""))
    code = code.strip()
    if code:
        coded = _running(service, day).filter(code__iexact=code).first()
        if coded is None:
            raise DomainError("promo_invalid", "Промокод не найден или сейчас не действует")
        used = Appointment.objects.filter(promo=coded, client_id=client_id).exclude(
            status__in=[AppointmentStatus.CANCELLED, AppointmentStatus.EXPIRED]
        )
        if client_id is not None and used.exists():
            raise DomainError("promo_used", "Этот промокод вы уже использовали")
        candidates.append(coded)
    scored = [(amount_of(promo, service.price), promo) for promo in candidates]
    if not scored:
        return None, ZERO
    discount, promo = max(scored, key=lambda item: item[0])
    return (promo, discount) if discount > 0 else (None, ZERO)


def sale_price(service: Service, day: date) -> Decimal | None:
    """Цена со скидкой без кода на этот день — для карточки барбера; None — скидки нет."""
    _, discount = best(service, day)
    return service.price - discount if discount > 0 else None
