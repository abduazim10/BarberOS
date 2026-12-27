from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.core import tenant
from apps.identity.models import TelegramUser

from .models import BookingSettings, Plan, PlanCode, Shop, Workspace, WorkspaceStatus, remember_old_slug

TRIAL_DAYS = 14  # D51: пробный период каждому новому барберу и шопу


@transaction.atomic
def create_workspace(owner: TelegramUser, slug: str, display_name: str, shop: Shop | None = None) -> Workspace:
    """Создать рабочее пространство барбера с настройками записи по умолчанию.

    Используется регистрацией по приглашению (этап 2). Барбер шопа получает подписку шопа (D46)."""
    workspace = Workspace(owner=owner, slug=slug.lower(), display_name=display_name, shop=shop)
    owner_workspace = shop.workspaces.filter(owner_id=shop.owner_id).first() if shop else None
    if owner_workspace is not None:
        workspace.plan = owner_workspace.plan
        workspace.status = owner_workspace.status
        workspace.active_until = owner_workspace.active_until
        workspace.stopped_at = owner_workspace.stopped_at
        workspace.theme = owner_workspace.theme  # салон выглядит одинаково; мастер может сменить (D62)
    workspace.full_clean()
    workspace.save()
    with tenant.tenant_context(workspace.id):
        BookingSettings.objects.create(workspace=workspace)
    record_event(
        action="workspace.created",
        actor_telegram_id=owner.telegram_id,
        workspace_id=workspace.id,
        object_type="workspace",
        object_id=str(workspace.id),
    )
    return workspace


def start_trial(workspace: Workspace) -> None:
    """Новый кабинет сразу работает 14 дней бесплатно (D51). Потом — как обычная подписка:
    напоминания за 3 и 1 день, админ продлевает после оплаты или останавливает вручную (D29)."""
    plan = Plan.objects.filter(code=PlanCode.SHOP_1 if workspace.shop_id else PlanCode.TARIFF_1).first()
    if plan is None:
        return  # тарифов нет (пустая база) — кабинет ждёт ручной активации, как раньше
    tz = ZoneInfo(workspace.timezone)
    last_day = timezone.now().astimezone(tz).date() + timedelta(days=TRIAL_DAYS)
    workspace.plan = plan
    workspace.status = WorkspaceStatus.ACTIVE
    workspace.active_until = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=tz) - timedelta(seconds=1)
    workspace.save(update_fields=["plan", "status", "active_until", "updated_at"])
    record_event(
        action="workspace.trial_started",
        workspace_id=workspace.id,
        object_type="workspace",
        object_id=str(workspace.id),
        details={"plan": plan.code, "active_until": workspace.active_until},
    )


def update_profile(actor: TelegramUser, workspace: Workspace, changes: dict[str, Any]) -> Workspace:
    """Изменить профиль и место работы барбера. Значения уже проверены сериализатором.

    Смена карты для предоплаты: в журнал — только маскированный номер, барберу — уведомление
    (раздел 8, п. 7), чтобы подмену карты нельзя было провести незаметно.
    """
    from apps.notifications.appointments import card_changed, mask_card

    card_changed_now = "card_number" in changes and changes["card_number"] != workspace.card_number
    before = {field: getattr(workspace, field) for field in changes}
    for field, value in changes.items():
        setattr(workspace, field, value)
    workspace.save(update_fields=[*changes.keys(), "updated_at"])
    if "slug" in changes:
        remember_old_slug(before["slug"], workspace=workspace)
    after = dict(changes)
    for snapshot in (before, after):
        if snapshot.get("card_number"):
            snapshot["card_number"] = mask_card(snapshot["card_number"])
    record_event(
        action="workspace.profile_updated",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace.id,
        object_type="workspace",
        object_id=str(workspace.id),
        details={"before": before, "after": after},
    )
    if card_changed_now:
        record_event(
            action="workspace.card_changed",
            actor_telegram_id=actor.telegram_id,
            workspace_id=workspace.id,
            object_type="workspace",
            object_id=str(workspace.id),
            details={"card": mask_card(workspace.card_number) if workspace.card_number else ""},
        )
        if workspace.card_number:
            card_changed(workspace)
    return workspace


def get_booking_settings() -> BookingSettings:
    """Настройки текущего workspace (контекст обязателен)."""
    return BookingSettings.objects.get()


def update_booking_settings(
    actor: TelegramUser, settings_obj: BookingSettings, changes: dict[str, Any]
) -> BookingSettings:
    before = {field: getattr(settings_obj, field) for field in changes}
    for field, value in changes.items():
        setattr(settings_obj, field, value)
    settings_obj.save(update_fields=[*changes.keys(), "updated_at"])
    record_event(
        action="booking_settings.updated",
        actor_telegram_id=actor.telegram_id,
        workspace_id=settings_obj.workspace_id,
        object_type="booking_settings",
        object_id=str(settings_obj.id),
        details={"before": before, "after": changes},
    )
    return settings_obj
