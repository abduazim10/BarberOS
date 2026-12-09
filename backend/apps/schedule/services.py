"""Изменения графика. Контекст workspace барбера уже включён (BarberScopedMixin)."""

from __future__ import annotations

import zoneinfo
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace

from .models import TimeOff, WorkPattern


def today_for(workspace: Workspace) -> date:
    """Сегодняшняя дата по часам барбера, а не сервера (сервер живёт в UTC)."""
    return timezone.now().astimezone(zoneinfo.ZoneInfo(workspace.timezone)).date()


def replace_week(actor: TelegramUser, workspace: Workspace, days: list[dict[str, Any]]) -> list[WorkPattern]:
    """Заменить недельный график целиком одной транзакцией."""
    # Проверку «на этот день уже есть записи» добавим вместе с записями (этап 4, раздел 4.4).
    with transaction.atomic():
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
