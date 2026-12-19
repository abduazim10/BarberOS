from __future__ import annotations

from typing import Any

from django.db import transaction

from apps.audit.services import record_event
from apps.core import tenant
from apps.identity.models import TelegramUser

from .models import BookingSettings, Shop, Workspace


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
