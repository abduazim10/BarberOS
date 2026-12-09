"""Общая основа для API кабинета барбера (/api/v1/barber/...)."""

from __future__ import annotations

from typing import Any

from rest_framework.request import Request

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


def current_workspace(request: Request) -> Workspace:
    """Workspace барбера, найденный разрешением IsBarber."""
    return request.workspace  # type: ignore[attr-defined, no-any-return]
