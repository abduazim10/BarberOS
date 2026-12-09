from __future__ import annotations

from typing import Any

from rest_framework import permissions
from rest_framework.request import Request

from apps.core.exceptions import DomainError
from apps.workspaces.models import WORKING_STATUSES, Workspace

from .models import AuthSession, TelegramUser
from .roles import is_admin


class IsPlatformAdmin(permissions.BasePermission):
    """Telegram ID в ADMIN_TELEGRAM_IDS и сессия выдана как админская (короткая)."""

    def has_permission(self, request: Request, view: Any) -> bool:
        user, session = request.user, request.auth
        return (
            isinstance(user, TelegramUser) and isinstance(session, AuthSession) and session.is_admin and is_admin(user)
        )


class IsBarber(permissions.BasePermission):
    """Владелец рабочего пространства, которое не остановлено.

    Найденный workspace кладётся в `request.workspace`; дальше BarberScopedMixin
    включает по нему контекст изоляции (менеджеры + RLS).
    """

    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        if not isinstance(user, TelegramUser):
            return False
        workspace = Workspace.objects.filter(owner=user).first()
        if workspace is None:
            return False
        if workspace.status not in WORKING_STATUSES:
            raise DomainError(
                "subscription_stopped",
                "Подписка остановлена. Свяжитесь с администратором.",
                http_status=403,
            )
        request.workspace = workspace  # type: ignore[attr-defined]
        return True
