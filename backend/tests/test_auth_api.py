from __future__ import annotations

import time
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.identity.models import AuthSession, TelegramUser
from tests.conftest import make_init_data

pytestmark = pytest.mark.django_db

LOGIN_URL = "/api/v1/auth/telegram"


def test_login_creates_user_and_session(api, bot_settings) -> None:  # type: ignore[no-untyped-def]
    response = api.post(LOGIN_URL, {"init_data": make_init_data(555, language_code="uz")}, format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["token"]
    assert body["user"]["telegram_id"] == 555
    assert body["user"]["language"] == "uz"
    assert body["roles"] == {"is_admin": False, "barber": None}
    session = AuthSession.objects.get(user__telegram_id=555)
    assert session.token_hash != body["token"]  # в БД только хэш


def test_invalid_init_data_returns_uniform_error(api, bot_settings) -> None:  # type: ignore[no-untyped-def]
    bad = make_init_data(555, token="111:another-bot-token-aaaaaaaaaaaaaaa")
    response = api.post(LOGIN_URL, {"init_data": bad}, format="json")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_init_data"
    assert not TelegramUser.objects.exists()


def test_stale_init_data_is_rejected(api, bot_settings) -> None:  # type: ignore[no-untyped-def]
    stale = make_init_data(555, auth_date=int(time.time()) - 601)
    assert api.post(LOGIN_URL, {"init_data": stale}, format="json").status_code == 401


def test_login_unavailable_without_bot_token(api, settings) -> None:  # type: ignore[no-untyped-def]
    settings.TELEGRAM_BOT_TOKEN = ""
    response = api.post(LOGIN_URL, {"init_data": make_init_data(555)}, format="json")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "auth_unavailable"


def test_me_requires_token(api) -> None:  # type: ignore[no-untyped-def]
    response = api.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_and_logout(login) -> None:  # type: ignore[no-untyped-def]
    client = login(777)
    assert client.get("/api/v1/auth/me").json()["user"]["telegram_id"] == 777

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_language_can_be_changed_from_mini_app(login) -> None:  # type: ignore[no-untyped-def]
    client = login(779)
    me = client.get("/api/v1/auth/me").json()["user"]
    assert me["language"] == "ru" and me["has_verified_phone"] is False

    changed = client.patch("/api/v1/auth/me", {"language": "uz"}, format="json")
    assert changed.json()["user"]["language"] == "uz"
    assert TelegramUser.objects.get(telegram_id=779).language_chosen_at is not None
    assert client.patch("/api/v1/auth/me", {"language": "en"}, format="json").status_code == 400


def test_expired_session_is_rejected(login) -> None:  # type: ignore[no-untyped-def]
    client = login(778)
    AuthSession.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert client.get("/api/v1/auth/me").status_code == 401


def test_forged_bearer_token_is_rejected(api) -> None:  # type: ignore[no-untyped-def]
    api.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert api.get("/api/v1/auth/me").status_code == 401


def test_admin_gets_short_admin_session(login, bot_settings) -> None:  # type: ignore[no-untyped-def]
    bot_settings.ADMIN_TELEGRAM_IDS = frozenset({900})
    client = login(900)

    session = AuthSession.objects.get(user__telegram_id=900)
    assert session.is_admin
    assert session.expires_at - timezone.now() <= timedelta(seconds=bot_settings.ADMIN_SESSION_TTL_SECONDS)
    assert client.get("/api/v1/auth/me").json()["roles"]["is_admin"] is True


def test_admin_session_dies_when_removed_from_allowlist(login, bot_settings) -> None:  # type: ignore[no-untyped-def]
    bot_settings.ADMIN_TELEGRAM_IDS = frozenset({901})
    client = login(901)
    bot_settings.ADMIN_TELEGRAM_IDS = frozenset()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_barber_role_comes_from_server(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    owner = make_user(telegram_id=902)
    workspace = make_workspace(owner=owner)
    roles = login(902).get("/api/v1/auth/me").json()["roles"]
    assert roles["barber"] == {
        "workspace_id": str(workspace.id),
        "slug": workspace.slug,
        "status": "pending_activation",
        "shop": None,
    }


def test_login_is_rate_limited(api, bot_settings, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from rest_framework.throttling import ScopedRateThrottle

    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"auth": "2/min"})
    codes = [api.post(LOGIN_URL, {"init_data": "bad"}, format="json").status_code for _ in range(3)]
    assert codes == [401, 401, 429]
