from __future__ import annotations

import json
from urllib.parse import parse_qsl, urlencode

import pytest

from apps.identity.init_data import InitDataError, sign_init_data, validate_init_data
from tests.conftest import TEST_BOT_TOKEN, make_init_data

NOW = 1_800_000_000


def check(init_data: str, now: int = NOW, max_age: int = 600, token: str = TEST_BOT_TOKEN):  # type: ignore[no-untyped-def]
    return validate_init_data(init_data, bot_token=token, max_age_seconds=max_age, now=now)


def test_valid_init_data_returns_user() -> None:
    result = check(make_init_data(42, auth_date=NOW - 5, extra={"start_param": "b_aziz"}))
    assert result.user.id == 42
    assert result.start_param == "b_aziz"


def test_signature_field_is_part_of_signed_data() -> None:
    # Telegram добавляет поле signature; для проверки по hash оно входит в data-check-string.
    assert check(make_init_data(42, auth_date=NOW, extra={"signature": "abc"})).user.id == 42


def _tamper(init_data: str, **changes: str) -> str:
    fields = dict(parse_qsl(init_data))
    fields.update(changes)
    return urlencode(fields)


def test_tampered_user_id_is_rejected() -> None:
    original = make_init_data(42, auth_date=NOW)
    user = json.loads(dict(parse_qsl(original))["user"])
    user["id"] = 777
    with pytest.raises(InitDataError) as exc:
        check(_tamper(original, user=json.dumps(user)))
    assert exc.value.reason == "bad_signature"


def test_other_bot_token_is_rejected() -> None:
    with pytest.raises(InitDataError, match="bad_signature"):
        check(make_init_data(42, auth_date=NOW, token="999:other-bot-token-xxxxxxxxxxxxxxxx"))


def test_expired_init_data_is_rejected() -> None:
    with pytest.raises(InitDataError, match="expired"):
        check(make_init_data(42, auth_date=NOW - 601))


def test_future_auth_date_is_rejected() -> None:
    with pytest.raises(InitDataError, match="auth_date_in_future"):
        check(make_init_data(42, auth_date=NOW + 3600))


@pytest.mark.parametrize("payload", ["", "a=1", "hash=", "x" * 5000])
def test_malformed_init_data_is_rejected(payload: str) -> None:
    with pytest.raises(InitDataError):
        check(payload)


def test_duplicate_fields_are_rejected() -> None:
    with pytest.raises(InitDataError, match="duplicate_field"):
        check(make_init_data(42, auth_date=NOW) + "&auth_date=1")


def test_bot_users_are_rejected() -> None:
    fields = {"auth_date": str(NOW), "user": json.dumps({"id": 5, "is_bot": True})}
    with pytest.raises(InitDataError, match="bad_user"):
        check(sign_init_data(fields, TEST_BOT_TOKEN))


def test_missing_bot_token_fails_closed() -> None:
    with pytest.raises(InitDataError, match="bot_token_not_configured"):
        check(make_init_data(42, auth_date=NOW), token="")
