"""Приглашения барберов: создание одноразовой ссылки и регистрация по ней (раздел 3.2)."""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.identity.models import TelegramUser
from apps.identity.services import hash_token

from .models import Invite, Workspace
from .services import create_workspace

INVITE_PAYLOAD_PREFIX = "inv_"
FALLBACK_SLUG_PREFIX = "master"
SLUG_MAX_LENGTH = 32
SLUG_MIN_LENGTH = 3
MAX_NUMBERED_SLUG_ATTEMPTS = 50


@dataclass(frozen=True)
class CreatedInvite:
    invite: Invite
    token: str  # показывается один раз; в БД только хэш

    @property
    def start_payload(self) -> str:
        return INVITE_PAYLOAD_PREFIX + self.token


class InviteError(Exception):
    """Приглашение нельзя использовать. reason: not_found | expired | used | already_barber."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def create_invite(created_by_telegram_id: int | None) -> CreatedInvite:
    token = secrets.token_urlsafe(16)
    invite = Invite.objects.create(
        token_hash=hash_token(token),
        created_by_telegram_id=created_by_telegram_id,
        expires_at=timezone.now() + timedelta(days=settings.INVITE_TTL_DAYS),
    )
    record_event(
        action="invite.created",
        actor_telegram_id=created_by_telegram_id,
        object_type="invite",
        object_id=str(invite.id),
    )
    return CreatedInvite(invite=invite, token=token)


def ensure_invite_usable(token: str, user: TelegramUser) -> None:
    """Проверить приглашение заранее (до запроса контакта), ничего не меняя.

    Окончательная проверка всё равно повторяется в redeem_invite под блокировкой.
    """
    _require_usable(Invite.objects.filter(token_hash=hash_token(token)).first(), user)


def _require_usable(invite: Invite | None, user: TelegramUser) -> Invite:
    """Вернуть приглашение, если им можно воспользоваться, иначе бросить InviteError."""
    if invite is None:
        raise InviteError("not_found")
    if invite.used_at is not None:
        raise InviteError("used")
    if invite.expires_at <= timezone.now():
        raise InviteError("expired")
    if Workspace.objects.filter(owner=user).exists():
        raise InviteError("already_barber")
    return invite


@transaction.atomic
def redeem_invite(token: str, user: TelegramUser) -> Workspace:
    """Зарегистрировать пользователя барбером по приглашению.

    Строка приглашения блокируется (SELECT ... FOR UPDATE), поэтому два одновременных
    нажатия одной ссылки не создадут два кабинета.
    """
    locked = Invite.objects.select_for_update().filter(token_hash=hash_token(token)).first()
    invite = _require_usable(locked, user)

    workspace = create_workspace(
        owner=user,
        slug=generate_unique_slug(user),
        display_name=user.full_name or user.username or "Мастер",
    )
    invite.used_at = timezone.now()
    invite.used_by = user
    invite.workspace = workspace
    invite.save(update_fields=["used_at", "used_by", "workspace", "updated_at"])
    record_event(
        action="invite.redeemed",
        actor_telegram_id=user.telegram_id,
        workspace_id=workspace.id,
        object_type="invite",
        object_id=str(invite.id),
    )
    return workspace


def generate_unique_slug(user: TelegramUser) -> str:
    """Адрес барбера для клиентской ссылки (b_<slug>). Берём username Telegram, если он
    подходит и свободен; иначе — «master» с числом. Барбер сможет сменить адрес позже."""
    base = _clean_slug(user.username)
    if base:
        if not _slug_taken(base):
            return base
        for number in range(2, MAX_NUMBERED_SLUG_ATTEMPTS):
            suffix = f"_{number}"
            candidate = base[: SLUG_MAX_LENGTH - len(suffix)] + suffix
            if not _slug_taken(candidate):
                return candidate
    while True:
        candidate = f"{FALLBACK_SLUG_PREFIX}{secrets.randbelow(900_000) + 100_000}"
        if not _slug_taken(candidate):
            return candidate


def _clean_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9_]", "", raw.lower()).lstrip("_")[:SLUG_MAX_LENGTH]
    return slug if len(slug) >= SLUG_MIN_LENGTH else ""


def _slug_taken(slug: str) -> bool:
    return Workspace.objects.filter(slug__iexact=slug).exists()
