from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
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
        target = request.headers.get(SHOP_BARBER_HEADER)
        if target:
            workspace = _shop_member(workspace, target, request, view)
            request.acting_shop_owner = user  # type: ignore[attr-defined]
        request.workspace = workspace  # type: ignore[attr-defined]
        return True


SHOP_BARBER_HEADER = "X-Shop-Barber"


def _shop_member(own: Workspace, target: str, request: Request, view: Any) -> Workspace:
    """Владелец шопа работает в кабинете своего мастера (D56): только на разделах, где view
    объявил shop_owner_area (услуги, график, выходные, записи), и только своего шопа."""
    area = getattr(view, "shop_owner_area", None)
    read_only = getattr(view, "shop_owner_read_only", False)
    if area is None or (read_only and request.method not in permissions.SAFE_METHODS):
        raise DomainError("not_allowed_for_owner", "Этот раздел мастер ведёт сам", http_status=403)
    member = None
    if own.is_shop_owner:
        try:
            member = Workspace.objects.filter(pk=target, shop=own.shop, owner__isnull=False).first()
        except (ValueError, DjangoValidationError):
            member = None
    if member is None or member.pk == own.pk or member.status not in WORKING_STATUSES:
        raise DomainError("not_found", "Мастер не найден", http_status=404)
    return member
