"""Контекст текущего рабочего пространства (tenant).

Два уровня защиты:
1. Менеджер TenantManager фильтрует по текущему workspace и падает, если контекст не задан.
2. PostgreSQL RLS: политика сравнивает workspace_id строки с настройкой app.workspace_id,
   которую мы выставляем через set_config(..., is_local=true) внутри транзакции.
   Без настройки политика не пропускает ни одной строки (fail-closed).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from django.db import connection, transaction

_current_workspace: ContextVar[uuid.UUID | None] = ContextVar("current_workspace", default=None)


class TenantContextMissing(RuntimeError):
    """Обращение к данным барбера без установленного контекста workspace."""


class TenantMismatch(RuntimeError):
    """Попытка записать строку чужого workspace."""


def get_current_workspace_id() -> uuid.UUID | None:
    return _current_workspace.get()


def require_current_workspace_id() -> uuid.UUID:
    workspace_id = _current_workspace.get()
    if workspace_id is None:
        raise TenantContextMissing("Не задан контекст рабочего пространства")
    return workspace_id


def _set_db_setting(workspace_id: uuid.UUID | None) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.workspace_id', %s, true)",
            [str(workspace_id) if workspace_id else ""],
        )


def activate(workspace_id: uuid.UUID) -> None:
    """Включить контекст в уже открытой транзакции (например, внутри ATOMIC_REQUESTS)."""
    if not connection.in_atomic_block:
        raise RuntimeError("Контекст tenant можно включать только внутри транзакции")
    _current_workspace.set(workspace_id)
    _set_db_setting(workspace_id)


def clear() -> None:
    """Сбросить контекст процесса. Настройка БД сама исчезает в конце транзакции."""
    _current_workspace.set(None)


@contextmanager
def tenant_context(workspace_id: uuid.UUID) -> Iterator[None]:
    """Выполнить блок в транзакции от имени workspace (для сервисов, задач, тестов)."""
    previous = _current_workspace.get()
    with transaction.atomic():
        token = _current_workspace.set(workspace_id)
        _set_db_setting(workspace_id)
        try:
            yield
        except BaseException:
            # Откат транзакции/точки сохранения сам вернёт прежнее значение set_config.
            _current_workspace.reset(token)
            raise
        else:
            _current_workspace.reset(token)
            _set_db_setting(previous)


@contextmanager
def own_records_context(telegram_user_id: uuid.UUID) -> Iterator[None]:
    """Разрешить пользователю читать СВОИ строки во всех рабочих пространствах.

    Нужно клиенту, который ходит к нескольким барберам: «к кому записаться», «мои записи».
    Работает через отдельную RLS-политику «только чтение своих строк» (app.telegram_user_id).
    Чужие строки и запись в чужие пространства по-прежнему недоступны.
    """
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('app.telegram_user_id', %s, true)", [str(telegram_user_id)])
        yield
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('app.telegram_user_id', '', true)")
