"""Проверка подписи initData Telegram Mini App.

Алгоритм (core.telegram.org/bots/webapps, «Validating data received via the Mini App»):
    secret_key = HMAC_SHA256(key="WebAppData", msg=bot_token)
    hash       = hex(HMAC_SHA256(key=secret_key, msg=data_check_string))
где data_check_string — все поля, кроме `hash`, в виде `key=value`, отсортированные по ключу,
через перевод строки.

Личность пользователя берётся ТОЛЬКО из проверенного поля `user`.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode


class InitDataError(ValueError):
    """initData не прошёл проверку. Причина — в `reason` (для логов, не для клиента)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class TelegramWebAppUser:
    id: int
    first_name: str
    last_name: str
    username: str
    language_code: str


@dataclass(frozen=True)
class ValidatedInitData:
    user: TelegramWebAppUser
    auth_date: int
    start_param: str  # только подсказка маршрутизации, НЕ авторизация


_MAX_LENGTH = 4096
_FUTURE_SKEW_SECONDS = 60


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def sign_init_data(fields: dict[str, str], bot_token: str) -> str:
    """Подписать поля так же, как Telegram. Нужен тестам и локальной отладке."""
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    digest = hmac.new(_secret_key(bot_token), check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def validate_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int,
    now: int | None = None,
) -> ValidatedInitData:
    if not bot_token:
        raise InitDataError("bot_token_not_configured")
    if not init_data or len(init_data) > _MAX_LENGTH:
        raise InitDataError("bad_length")

    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InitDataError("unparseable") from exc

    fields: dict[str, str] = {}
    for key, value in pairs:
        if key in fields:
            raise InitDataError("duplicate_field")
        fields[key] = value

    received_hash = fields.pop("hash", "")
    if not received_hash:
        raise InitDataError("missing_hash")

    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    expected = hmac.new(_secret_key(bot_token), check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise InitDataError("bad_signature")

    try:
        auth_date = int(fields["auth_date"])
    except (KeyError, ValueError) as exc:
        raise InitDataError("bad_auth_date") from exc

    current = int(time.time()) if now is None else now
    if auth_date > current + _FUTURE_SKEW_SECONDS:
        raise InitDataError("auth_date_in_future")
    if current - auth_date > max_age_seconds:
        raise InitDataError("expired")

    try:
        raw_user = json.loads(fields["user"])
        user_id = int(raw_user["id"])
    except (KeyError, ValueError, TypeError) as exc:
        raise InitDataError("bad_user") from exc
    if user_id <= 0 or raw_user.get("is_bot"):
        raise InitDataError("bad_user")

    user = TelegramWebAppUser(
        id=user_id,
        first_name=str(raw_user.get("first_name", ""))[:128],
        last_name=str(raw_user.get("last_name", ""))[:128],
        username=str(raw_user.get("username", ""))[:64],
        language_code=str(raw_user.get("language_code", ""))[:16],
    )
    return ValidatedInitData(user=user, auth_date=auth_date, start_param=fields.get("start_param", "")[:128])
