"""Общая основа для API кабинета барбера (/api/v1/barber/...)."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import tenant
from apps.identity.permissions import IsBarber

from .models import Workspace


class BarberScopedMixin:
    """Для endpoint-ов барбера: после проверки прав включает контекст его workspace.

    После этого все запросы к таблицам барбера видят только его строки — и через
    менеджер моделей, и на уровне PostgreSQL (RLS). Чужой ID в адресе даёт 404.

    Запрос уже идёт в транзакции (ATOMIC_REQUESTS), поэтому set_config(..., true)
    живёт ровно до конца запроса; TenantResetMiddleware сбрасывает contextvar.
    """

    permission_classes = [IsBarber]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)  # type: ignore[misc]
        tenant.activate(current_workspace(request).id)

    def finalize_response(self, request: Request, response: Response, *args: Any, **kwargs: Any) -> Response:
        response = super().finalize_response(request, response, *args, **kwargs)  # type: ignore[misc]
        owner = getattr(request, "acting_shop_owner", None)
        if owner is not None and request.method not in SAFE_METHODS and response.status_code < 400:
            from apps.notifications.appointments import shop_owner_changed

            shop_owner_changed(current_workspace(request), owner, self.shop_owner_area)  # type: ignore[attr-defined]
        return response


def current_workspace(request: Request) -> Workspace:
    """Workspace барбера, найденный разрешением IsBarber."""
    return request.workspace  # type: ignore[attr-defined, no-any-return]
