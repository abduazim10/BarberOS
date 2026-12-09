"""Действия барбера с карточками клиентов (разделы 3.9 и 3.13 спецификации).

Контекст workspace барбера уже включён (BarberScopedMixin).
"""

from __future__ import annotations

import secrets

from django.utils import timezone

from apps.audit.services import record_event
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.identity.services import hash_token, normalize_phone
from apps.workspaces.models import Workspace

from .models import Client, CreatedBy, PhoneSource

CLIENT_LINK_PREFIX = "c_"


def create_manual_client(actor: TelegramUser, name: str, phone: str) -> Client:
    """Клиент без Telegram (например, позвонил по телефону). Дубли разрешены (решение D16)."""
    normalized = ""
    if phone.strip():
        normalized = normalize_phone(phone) or ""
        if not normalized:
            raise DomainError("bad_phone", "Не удалось распознать номер телефона")
    client = Client.objects.create(
        name=name.strip(),
        phone=normalized,
        phone_source=PhoneSource.BARBER if normalized else "",
        created_by=CreatedBy.BARBER,
    )
    _audit(actor, client, "client.created_manually")
    return client


def issue_link(actor: TelegramUser, workspace: Workspace, client: Client) -> str:
    """Выдать (или перевыпустить) ссылку привязки к Telegram. Старая ссылка перестаёт работать.

    Формат start-параметра: c_<id барбера без дефисов><токен>. ID барбера нужен, чтобы
    найти карточку, не заглядывая в данные других барберов.
    """
    if client.telegram_user_id is not None:
        raise DomainError("already_linked", "Клиент уже подключён к боту")
    token = secrets.token_urlsafe(16)
    client.link_token_hash = hash_token(token)
    client.link_failed_attempts = 0
    client.save(update_fields=["link_token_hash", "link_failed_attempts", "updated_at"])
    _audit(actor, client, "client.link_issued")
    return f"{CLIENT_LINK_PREFIX}{workspace.id.hex}{token}"


def unlink_telegram(actor: TelegramUser, client: Client) -> Client:
    """Отвязать Telegram от карточки (если по ссылке подключился не тот человек)."""
    client.telegram_user = None
    client.linked_at = None
    client.save(update_fields=["telegram_user", "linked_at", "updated_at"])
    _audit(actor, client, "client.unlinked")
    return client


def set_blocked(actor: TelegramUser, client: Client, blocked: bool) -> Client:
    """Заблокированный клиент не может сам записаться к этому барберу."""
    client.is_blocked = blocked
    client.blocked_at = timezone.now() if blocked else None
    client.save(update_fields=["is_blocked", "blocked_at", "updated_at"])
    _audit(actor, client, "client.blocked" if blocked else "client.unblocked")
    return client


def _audit(actor: TelegramUser, client: Client, action: str) -> None:
    record_event(
        action=action,
        actor_telegram_id=actor.telegram_id,
        workspace_id=client.workspace_id,
        object_type="client",
        object_id=str(client.id),
    )
