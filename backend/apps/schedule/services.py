"""Изменения графика. Контекст workspace барбера уже включён (BarberScopedMixin)."""

from __future__ import annotations

import zoneinfo
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.booking import services as booking
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace

from .models import TimeOff, WorkPattern


def today_for(workspace: Workspace) -> date:
    """Сегодняшняя дата по часам барбера, а не сервера (сервер живёт в UTC)."""
    return timezone.now().astimezone(zoneinfo.ZoneInfo(workspace.timezone)).date()


def replace_week(actor: TelegramUser, workspace: Workspace, days: list[dict[str, Any]]) -> list[WorkPattern]:
    """Заменить недельный график целиком одной транзакцией.

    Уже созданные записи остаются как есть: новый график влияет только на новые записи.
    """
    with transaction.atomic():
        booking.lock_schedule(workspace.id)  # не пересчитывать слоты, пока меняется неделя
        WorkPattern.objects.all().delete()
        created = [WorkPattern.objects.create(**day) for day in days]
    record_event(
        action="schedule.week_replaced",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace.id,
        object_type="work_pattern",
        details={"days": days},
    )
    return created


def add_time_off(actor: TelegramUser, workspace: Workspace, data: dict[str, Any]) -> TimeOff:
    # Блокировка расписания: параллельно никто не запишется на эти дни, пока мы проверяем.
    booking.lock_schedule(workspace.id)
    conflicts = _appointments_on_days(workspace, data["starts_on"], data["ends_on"])
    if conflicts:
        # Раздел 4.4: записи автоматически не отменяем — барбер сначала переносит или отменяет их сам.
        raise DomainError(
            "time_off_conflicts",
            "На эти дни уже есть записи. Перенесите или отмените их, затем отметьте выходной.",
            details={"appointments": booking.describe(conflicts, zoneinfo.ZoneInfo(workspace.timezone))},
        )
    if TimeOff.objects.filter(starts_on__lte=data["ends_on"], ends_on__gte=data["starts_on"]).exists():
        raise DomainError("time_off_overlap", "Этот период пересекается с уже отмеченным выходным")
    try:
        # Точка сохранения: если параллельный запрос успел первым, ограничение БД
        # (time_off_no_overlap) откатит только эту вставку.
        with transaction.atomic():
            time_off = TimeOff.objects.create(**data)
    except IntegrityError as error:
        raise DomainError("time_off_overlap", "Этот период пересекается с уже отмеченным выходным") from error
    record_event(
        action="time_off.added",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace.id,
        object_type="time_off",
        object_id=str(time_off.id),
        details=data,
    )
    return time_off


def _appointments_on_days(workspace: Workspace, first_day: date, last_day: date) -> list[Any]:
    tz = zoneinfo.ZoneInfo(workspace.timezone)
    return [
        item for item in booking.upcoming_appointments() if first_day <= item.start_at.astimezone(tz).date() <= last_day
    ]


def delete_time_off(actor: TelegramUser, time_off: TimeOff) -> None:
    details = {"starts_on": time_off.starts_on, "ends_on": time_off.ends_on}
    time_off_id, workspace_id = time_off.id, time_off.workspace_id
    time_off.delete()
    record_event(
        action="time_off.deleted",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace_id,
        object_type="time_off",
        object_id=str(time_off_id),
        details=details,
    )
