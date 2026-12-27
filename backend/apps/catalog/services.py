"""Изменения услуг. Контекст workspace барбера уже включён (BarberScopedMixin)."""

from __future__ import annotations

from typing import Any

from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone

from apps.audit.services import record_event
from apps.identity.models import TelegramUser
from apps.workspaces.photos import replace_photo

from .models import Service


def active_services() -> Any:
    """Услуги барбера без архивных (удалённых)."""
    return Service.objects.filter(archived_at__isnull=True)


def create_service(actor: TelegramUser, data: dict[str, Any]) -> Service:
    service = Service.objects.create(**data)
    _audit(actor, service, "service.created", {"after": data})
    return service


def update_service(actor: TelegramUser, service: Service, changes: dict[str, Any]) -> Service:
    # Уже созданные записи не меняются: в них сохраняется копия цены и длительности (этап 4).
    before = {field: getattr(service, field) for field in changes}
    for field, value in changes.items():
        setattr(service, field, value)
    service.save(update_fields=[*changes.keys(), "updated_at"])
    _audit(actor, service, "service.updated", {"before": before, "after": changes})
    return service


def set_service_photo(actor: TelegramUser, service: Service, upload: UploadedFile | None) -> None:
    """Поставить фото услуги; upload=None — убрать."""
    replace_photo(service.photo, upload)
    _audit(actor, service, "service.photo_changed", {"removed": upload is None})


def archive_service(actor: TelegramUser, service: Service) -> None:
    """«Удаление» услуги: она пропадает из списка и из записи, но остаётся в истории."""
    service.archived_at = timezone.now()
    service.is_active = False
    service.save(update_fields=["archived_at", "is_active", "updated_at"])
    _audit(actor, service, "service.archived", {})


def _audit(actor: TelegramUser, service: Service, action: str, details: dict[str, Any]) -> None:
    record_event(
        action=action,
        actor_telegram_id=actor.telegram_id,
        workspace_id=service.workspace_id,
        object_type="service",
        object_id=str(service.id),
        details=details,
    )
