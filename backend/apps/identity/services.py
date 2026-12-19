from __future__ import annotations

import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event

from .init_data import InitDataError, validate_init_data
from .models import AuthSession, Language, TelegramUser
from .roles import is_admin

logger = logging.getLogger(__name__)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class IssuedSession:
    token: str
    session: AuthSession


def _language_from_code(code: str) -> str:
    return Language.UZ if code.lower().startswith("uz") else Language.RU


class TelegramProfile(Protocol):
    """Данные пользователя, которые прислал Telegram (из initData или из апдейта бота)."""

    @property
    def id(self) -> int: ...
    @property
    def first_name(self) -> str: ...
    @property
    def last_name(self) -> str: ...
    @property
    def username(self) -> str: ...
    @property
    def language_code(self) -> str: ...


@dataclass(frozen=True)
class BotUserProfile:
    """Профиль из апдейта бота (aiogram User) в виде, который понимает upsert_telegram_user."""

    id: int
    first_name: str = ""
    last_name: str = ""
    username: str = ""
    language_code: str = ""


def upsert_telegram_user(profile: TelegramProfile, *, mark_auth: bool = False) -> TelegramUser:
    """Найти пользователя по Telegram ID или создать его. Имя и username обновляются всегда,
    язык — только при создании: дальше его выбирает сам пользователь.

    Своя транзакция: блокировка строки (select_for_update) без неё падает, а вызывать функцию
    могут и вне транзакции. Внутри чужой транзакции это просто точка сохранения."""
    with transaction.atomic():
        return _upsert_telegram_user(profile, mark_auth=mark_auth)


def _upsert_telegram_user(profile: TelegramProfile, *, mark_auth: bool) -> TelegramUser:
    user, created = TelegramUser.objects.select_for_update().get_or_create(
        telegram_id=profile.id,
        defaults={
            "first_name": profile.first_name[:128],
            "last_name": profile.last_name[:128],
            "username": profile.username[:64],
            "language": _language_from_code(profile.language_code),
        },
    )
    if not created:
        user.first_name = profile.first_name[:128]
        user.last_name = profile.last_name[:128]
        user.username = profile.username[:64]
    if mark_auth:
        user.last_auth_at = timezone.now()
    user.save()
    return user


class ContactRejected(Exception):
    """Контакт не принят: прислан чужой номер или номер в неверном формате."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


MIN_PHONE_DIGITS = 9
MAX_PHONE_DIGITS = 15  # предел формата E.164


def normalize_phone(raw: str) -> str | None:
    """Привести номер к формату E.164 (+998901234567). Telegram иногда присылает без «+»."""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not MIN_PHONE_DIGITS <= len(digits) <= MAX_PHONE_DIGITS:
        return None
    return "+" + digits


def save_own_contact(user: TelegramUser, contact_owner_telegram_id: int | None, raw_phone: str) -> TelegramUser:
    """Сохранить телефон из кнопки «Отправить мой контакт».

    Принимаем только СВОЙ контакт: Telegram указывает в контакте user_id его владельца.
    Пересланный чужой контакт отклоняется — иначе можно было бы назваться чужим номером.
    """
    if contact_owner_telegram_id != user.telegram_id:
        raise ContactRejected("not_own_contact")
    phone = normalize_phone(raw_phone)
    if phone is None:
        raise ContactRejected("bad_phone")
    user.phone = phone
    user.phone_verified_at = timezone.now()
    user.save(update_fields=["phone", "phone_verified_at", "updated_at"])
    return user


@transaction.atomic
def login_with_init_data(init_data: str, ip: str | None, user_agent: str) -> IssuedSession:
    """Проверить initData и выдать новую сессию. Бросает InitDataError."""
    try:
        validated = validate_init_data(
            init_data,
            bot_token=settings.TELEGRAM_BOT_TOKEN,
            max_age_seconds=settings.INIT_DATA_MAX_AGE_SECONDS,
        )
    except InitDataError as exc:
        logger.warning("initData отклонён: %s", exc.reason)
        raise

    user = upsert_telegram_user(validated.user, mark_auth=True)
    admin = is_admin(user)
    ttl = settings.ADMIN_SESSION_TTL_SECONDS if admin else settings.SESSION_TTL_SECONDS
    token = secrets.token_urlsafe(32)
    session = AuthSession.objects.create(
        user=user,
        token_hash=hash_token(token),
        is_admin=admin,
        expires_at=timezone.now() + timedelta(seconds=ttl),
        ip=ip,
        user_agent=user_agent[:255],
    )
    record_event(
        action="auth.session_created",
        actor_telegram_id=user.telegram_id,
        object_type="auth_session",
        object_id=str(session.id),
        details={"admin": admin},
        ip=ip,
    )
    return IssuedSession(token=token, session=session)


def find_active_session(token: str, now: datetime | None = None) -> AuthSession | None:
    moment = now or timezone.now()
    return (
        AuthSession.objects.select_related("user")
        .filter(token_hash=hash_token(token), revoked_at__isnull=True, expires_at__gt=moment)
        .first()
    )


def revoke_session(session: AuthSession) -> None:
    AuthSession.objects.filter(pk=session.pk, revoked_at__isnull=True).update(revoked_at=timezone.now())


def revoke_all_sessions(user: TelegramUser) -> int:
    return AuthSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
