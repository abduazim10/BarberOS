"""Карточки клиентов, которые появляются, когда человек приходит по ссылке барбера."""

from __future__ import annotations

from django.db.models import Q

from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace, WorkspaceStatus

from .models import Client, CreatedBy, PhoneSource


def get_or_create_client_card(workspace: Workspace, user: TelegramUser) -> Client:
    """Карточка клиента у этого барбера: найти по Telegram-аккаунту или создать.

    Вызывать только после того, как клиент подтвердил телефон контактом Telegram.
    """
    with tenant.tenant_context(workspace.id):
        client, created = Client.objects.get_or_create(
            telegram_user=user,
            defaults={
                "name": user.full_name or user.username or user.phone,
                "phone": user.phone,
                "phone_source": PhoneSource.TELEGRAM,
                "created_by": CreatedBy.CLIENT,
            },
        )
        if not created and user.phone and client.phone_source != PhoneSource.TELEGRAM:
            # Номер, подтверждённый Telegram, надёжнее введённого вручную.
            client.phone = user.phone
            client.phone_source = PhoneSource.TELEGRAM
            client.save(update_fields=["phone", "phone_source", "updated_at"])
        return client


def bookable_barbers_of(user: TelegramUser) -> list[Workspace]:
    """Барберы, у которых у пользователя есть карточка и к которым сейчас можно записаться.

    Читаем свои карточки во всех пространствах через политику own_rows_read.
    Заблокированные барбером карточки не показываем.
    """
    with tenant.own_records_context(user.id):
        workspace_ids = list(
            Client.all_tenants.filter(telegram_user=user)
            .filter(~Q(is_blocked=True))
            .values_list("workspace_id", flat=True)
        )
    return list(Workspace.objects.filter(id__in=workspace_ids, status=WorkspaceStatus.ACTIVE).order_by("display_name"))


def is_blocked_by(workspace: Workspace, user: TelegramUser) -> bool:
    with tenant.tenant_context(workspace.id):
        return Client.objects.filter(telegram_user=user, is_blocked=True).exists()
