from __future__ import annotations

import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event

from .init_data import InitDataError, ValidatedInitData, validate_init_data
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


def upsert_telegram_user(data: ValidatedInitData) -> TelegramUser:
    tg = data.user
    user, created = TelegramUser.objects.select_for_update().get_or_create(
        telegram_id=tg.id,
        defaults={
            "first_name": tg.first_name,
            "last_name": tg.last_name,
            "username": tg.username,
            "language": _language_from_code(tg.language_code),
        },
    )
    if not created:
        # Имя и username обновляем, язык — нет: его пользователь выбирает сам.
        user.first_name, user.last_name, user.username = tg.first_name, tg.last_name, tg.username
    user.last_auth_at = timezone.now()
    user.save()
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

    user = upsert_telegram_user(validated)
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
