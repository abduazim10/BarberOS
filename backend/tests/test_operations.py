"""Stage 10: служебные команды для сервера."""

from __future__ import annotations

import pytest
from django.core.management import CommandError, call_command

from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace

pytestmark = pytest.mark.django_db


def test_loadtest_data_needs_confirm_in_production(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("loadtest_data", "--create")


def test_loadtest_data_creates_silent_users_and_cleans_up(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = False
    call_command("loadtest_data", "--create", "--clients", "3", "--confirm")
    assert Workspace.objects.filter(slug="loadtest_barber", status="active").exists()
    people = TelegramUser.objects.filter(telegram_id__gte=990_000_000_001)
    assert people.count() == 4 and not people.filter(bot_blocked_at__isnull=True).exists()  # сообщения не уйдут

    call_command("loadtest_data", "--delete", "--confirm")
    assert not Workspace.objects.filter(slug="loadtest_barber").exists() and not people.exists()
