from __future__ import annotations

import uuid
from typing import Any

from apps.core.middleware import request_id_var

from .models import AuditEvent


def record_event(
    *,
    action: str,
    actor_telegram_id: int | None = None,
    workspace_id: uuid.UUID | None = None,
    object_type: str = "",
    object_id: str = "",
    details: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditEvent:
    """Записать событие. Не передавайте сюда токены, номера карт и прочие секреты."""
    return AuditEvent.objects.create(
        action=action,
        actor_telegram_id=actor_telegram_id,
        workspace_id=workspace_id,
        object_type=object_type,
        object_id=object_id,
        details=details or {},
        ip=ip,
        request_id=request_id_var.get(),
    )
