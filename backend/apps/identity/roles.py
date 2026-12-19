"""Определение роли пользователя. Только на сервере — Mini App роль себе не выбирает."""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from apps.workspaces.models import Workspace

from .models import TelegramUser


def is_admin(user: TelegramUser) -> bool:
    return user.telegram_id in settings.ADMIN_TELEGRAM_IDS


@dataclass(frozen=True)
class Roles:
    is_admin: bool
    workspace: Workspace | None  # рабочее пространство, если пользователь — барбер

    @property
    def is_barber(self) -> bool:
        return self.workspace is not None


def resolve_roles(user: TelegramUser) -> Roles:
    workspace = Workspace.objects.filter(owner=user).select_related("shop").first()
    return Roles(is_admin=is_admin(user), workspace=workspace)
