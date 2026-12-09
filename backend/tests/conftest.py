from __future__ import annotations

import itertools
import json
import time
from collections.abc import Callable

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.core import tenant
from apps.identity.init_data import sign_init_data
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace
from apps.workspaces.services import create_workspace

TEST_BOT_TOKEN = "123456789:TEST-token-for-unit-tests-only-000000"
_telegram_ids = itertools.count(1_000_001)


@pytest.fixture(autouse=True)
def _isolation() -> None:
    tenant.clear()
    cache.clear()


@pytest.fixture
def bot_settings(settings):  # type: ignore[no-untyped-def]
    settings.TELEGRAM_BOT_TOKEN = TEST_BOT_TOKEN
    settings.ADMIN_TELEGRAM_IDS = frozenset()
    settings.INIT_DATA_MAX_AGE_SECONDS = 600
    return settings


def make_init_data(
    telegram_id: int,
    *,
    auth_date: int | None = None,
    language_code: str = "ru",
    token: str = TEST_BOT_TOKEN,
    extra: dict[str, str] | None = None,
) -> str:
    user = {
        "id": telegram_id,
        "first_name": "Тест",
        "last_name": "",
        "username": "tester",
        "language_code": language_code,
    }
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAH-test",
        "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
        **(extra or {}),
    }
    return sign_init_data(fields, token)


@pytest.fixture
def api() -> APIClient:
    return APIClient()


@pytest.fixture
def make_user() -> Callable[..., TelegramUser]:
    def factory(telegram_id: int | None = None) -> TelegramUser:
        return TelegramUser.objects.create(telegram_id=telegram_id or next(_telegram_ids), first_name="Тест")

    return factory


@pytest.fixture
def make_workspace(make_user) -> Callable[..., Workspace]:  # type: ignore[no-untyped-def]
    counter = itertools.count(1)

    def factory(owner: TelegramUser | None = None, status: str | None = None) -> Workspace:
        workspace = create_workspace(owner or make_user(), slug=f"barber_{next(counter)}", display_name="Барбер")
        if status:
            Workspace.objects.filter(pk=workspace.pk).update(status=status)
            workspace.refresh_from_db()
        return workspace

    return factory


@pytest.fixture
def login(api, bot_settings):  # type: ignore[no-untyped-def]
    """Войти через initData и вернуть клиент с заголовком Authorization."""

    def do_login(telegram_id: int) -> APIClient:
        response = api.post("/api/v1/auth/telegram", {"init_data": make_init_data(telegram_id)}, format="json")
        assert response.status_code == 201, response.content
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['token']}")
        return client

    return do_login
