"""Привязка карточки клиента к Telegram по ссылке барбера (раздел 3.13, решение D16).

Клиент открывает t.me/<бот>?start=c_<id барбера><токен> и отправляет свой контакт.
Привязка происходит, только если номер из Telegram совпал с номером в карточке —
так переслать ссылку другому человеку бесполезно.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import Enum

from django.utils import timezone

from apps.audit.services import record_event
from apps.booking.models import Appointment
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import hash_token
from apps.workspaces.models import Workspace

from .manual import CLIENT_LINK_PREFIX
from .models import Client, PhoneSource

MAX_FAILED_ATTEMPTS = 5
_WORKSPACE_HEX_LENGTH = 32


class LinkOutcome(Enum):
    LINKED = "linked"  # карточка привязана к Telegram
    MERGED = "merged"  # у этого Telegram уже была карточка — объединили в одну
    PHONE_MISMATCH = "phone_mismatch"  # номер не совпал, ссылка ещё действует
    LINK_BLOCKED = "link_blocked"  # номер не совпал 5 раз — ссылка аннулирована
    OWN_LINK = "own_link"  # барбер открыл ссылку своего же клиента
    INVALID = "invalid"  # ссылка неверная, устарела или уже использована


@dataclass(frozen=True)
class LinkResult:
    outcome: LinkOutcome
    workspace: Workspace | None = None
    client_name: str = ""


def parse_link_payload(payload: str) -> tuple[uuid.UUID, str] | None:
    """c_<32 hex><токен> → (id барбера, токен). Неверный формат → None."""
    body = payload.removeprefix(CLIENT_LINK_PREFIX)
    workspace_hex, token = body[:_WORKSPACE_HEX_LENGTH], body[_WORKSPACE_HEX_LENGTH:]
    if not token:
        return None
    try:
        return uuid.UUID(hex=workspace_hex), token
    except ValueError:
        return None


def redeem_client_link(payload: str, user: TelegramUser) -> LinkResult:
    """Попробовать привязать карточку. Телефон пользователя уже подтверждён контактом."""
    parsed = parse_link_payload(payload)
    workspace = Workspace.objects.filter(pk=parsed[0]).first() if parsed else None
    if parsed is None or workspace is None:
        return LinkResult(LinkOutcome.INVALID)
    if workspace.owner_id == user.id:
        return LinkResult(LinkOutcome.OWN_LINK, workspace)

    with tenant.tenant_context(workspace.id):
        card = Client.objects.select_for_update().filter(link_token_hash=hash_token(parsed[1])).first()
        if card is None or card.telegram_user_id is not None:
            return LinkResult(LinkOutcome.INVALID, workspace)

        if card.phone and card.phone != user.phone:
            return _register_mismatch(card, workspace, user)

        existing = Client.objects.filter(telegram_user=user).first()
        if existing is not None:
            _merge_into(existing, card)
            _audit(user, workspace, existing, "client.link_merged")
            return LinkResult(LinkOutcome.MERGED, workspace, existing.name)

        card.telegram_user = user
        card.phone = user.phone
        card.phone_source = PhoneSource.TELEGRAM
        card.linked_at = timezone.now()
        card.link_token_hash = None
        card.save()
        _audit(user, workspace, card, "client.linked")
        return LinkResult(LinkOutcome.LINKED, workspace, card.name)


def _register_mismatch(card: Client, workspace: Workspace, user: TelegramUser) -> LinkResult:
    card.link_failed_attempts += 1
    blocked = card.link_failed_attempts >= MAX_FAILED_ATTEMPTS
    if blocked:
        card.link_token_hash = None  # защита от подбора номера: барбер выпустит новую ссылку
    card.save(update_fields=["link_failed_attempts", "link_token_hash", "updated_at"])
    _audit(user, workspace, card, "client.link_phone_mismatch")
    return LinkResult(LinkOutcome.LINK_BLOCKED if blocked else LinkOutcome.PHONE_MISMATCH, workspace, card.name)


def _merge_into(target: Client, duplicate: Client) -> None:
    """У этого Telegram уже есть карточка у барбера: переносим записи и заметки, дубль удаляем."""
    Appointment.objects.filter(client=duplicate).update(client=target)
    if duplicate.notes:
        target.notes = f"{target.notes}\n{duplicate.notes}".strip()
        target.save(update_fields=["notes", "updated_at"])
    duplicate.delete()


def _audit(user: TelegramUser, workspace: Workspace, client: Client, action: str) -> None:
    record_event(
        action=action,
        actor_telegram_id=user.telegram_id,
        workspace_id=workspace.id,
        object_type="client",
        object_id=str(client.id),
    )
