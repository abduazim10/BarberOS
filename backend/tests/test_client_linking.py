"""Ручные клиенты и ссылка привязки к Telegram со сверкой номера (раздел 3.13, D16)."""

from __future__ import annotations

import itertools

import pytest
from django.utils import timezone

from apps.bot import flows
from apps.bot.texts import t
from apps.clients.linking import MAX_FAILED_ATTEMPTS
from apps.clients.models import Client
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.workspaces.models import WorkspaceStatus

pytestmark = pytest.mark.django_db

CTX = flows.BotContext(bot_username="barberosuz_bot")
_ids = itertools.count(9_500_001)


@pytest.fixture
def barber(login, make_user, make_workspace):  # type: ignore[no-untyped-def]
    owner = make_user(telegram_id=next(_ids))
    workspace = make_workspace(owner=owner, status=WorkspaceStatus.ACTIVE)
    return workspace, login(owner.telegram_id)


def person(phone: str) -> BotUserProfile:
    """Человек в Telegram, уже выбравший язык и подтвердивший номер."""
    profile = BotUserProfile(id=next(_ids), first_name="Акмал")
    TelegramUser.objects.create(
        telegram_id=profile.id,
        first_name="Акмал",
        phone=phone,
        phone_verified_at=timezone.now(),
        language_chosen_at=timezone.now(),
    )
    return profile


def manual_client_with_link(api, phone: str = "+998935551234") -> tuple[str, str]:  # type: ignore[no-untyped-def]
    client_id = api.post("/api/v1/barber/clients", {"name": "Акмал", "phone": phone}, format="json").json()["id"]
    payload = api.post(f"/api/v1/barber/clients/{client_id}/link").json()["start_payload"]
    return client_id, payload


def test_matching_phone_links_card_and_notifies_barber(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, api = barber
    client_id, payload = manual_client_with_link(api)
    replies = flows.handle_start(person("+998935551234"), payload, CTX)

    assert replies[0].text.startswith(t("client_linked", "ru", name=workspace.display_name)[:20])
    notice = [reply for reply in replies if reply.chat_id == workspace.owner.telegram_id]
    assert notice and "Акмал" in notice[0].text
    card = api.get(f"/api/v1/barber/clients/{client_id}").json()
    assert card["has_telegram"] and not card["has_active_link"] and card["phone_source"] == "telegram"


def test_link_works_only_once(barber) -> None:  # type: ignore[no-untyped-def]
    _, api = barber
    _, payload = manual_client_with_link(api)
    flows.handle_start(person("+998935551234"), payload, CTX)
    replies = flows.handle_start(person("+998935551234"), payload, CTX)
    assert replies[0].text == t("client_link_invalid", "ru")


def test_other_phone_cannot_take_the_card(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, api = barber
    client_id, payload = manual_client_with_link(api)
    replies = flows.handle_start(person("+998901110000"), payload, CTX)

    assert replies[0].text == t("client_link_mismatch", "ru")
    assert any(reply.chat_id == workspace.owner.telegram_id for reply in replies)
    card = api.get(f"/api/v1/barber/clients/{client_id}").json()
    assert not card["has_telegram"] and card["has_active_link"]


def test_link_is_blocked_after_too_many_wrong_phones(barber) -> None:  # type: ignore[no-untyped-def]
    _, api = barber
    client_id, payload = manual_client_with_link(api)
    for _ in range(MAX_FAILED_ATTEMPTS):
        replies = flows.handle_start(person("+998901110000"), payload, CTX)
    assert replies[-1].text == t("barber_client_link_blocked", "ru", name="Акмал")
    assert not api.get(f"/api/v1/barber/clients/{client_id}").json()["has_active_link"]
    # Даже владелец номера теперь не подключится по старой ссылке — нужна новая.
    assert flows.handle_start(person("+998935551234"), payload, CTX)[0].text == t("client_link_invalid", "ru")


def test_card_without_phone_takes_phone_from_telegram(barber) -> None:  # type: ignore[no-untyped-def]
    _, api = barber
    client_id, payload = manual_client_with_link(api, phone="")
    flows.handle_start(person("+998977770000"), payload, CTX)
    card = api.get(f"/api/v1/barber/clients/{client_id}").json()
    assert card["has_telegram"] and card["phone"] == "+998977770000"


def test_existing_card_of_same_person_is_merged(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, api = barber
    profile = person("+998935551234")
    user = TelegramUser.objects.get(telegram_id=profile.id)
    with tenant.tenant_context(workspace.id):
        Client.objects.create(telegram_user=user, name="Акмал (из бота)")
    _, payload = manual_client_with_link(api)

    flows.handle_start(profile, payload, CTX)
    with tenant.tenant_context(workspace.id):
        assert Client.objects.count() == 1


def test_contact_is_requested_first_when_phone_unknown(barber) -> None:  # type: ignore[no-untyped-def]
    _, api = barber
    _, payload = manual_client_with_link(api)
    profile = BotUserProfile(id=next(_ids), first_name="Акмал")
    TelegramUser.objects.create(telegram_id=profile.id, language_chosen_at=timezone.now())

    ask = flows.handle_start(profile, payload, CTX)
    assert ask[0].request_contact_button
    done = flows.handle_contact(profile, profile.id, "998935551234", CTX)
    assert any(reply.text.startswith("Готово!") for reply in done)


def test_foreign_client_card_is_invisible_to_other_barber(barber, login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    _, api = barber
    client_id, _ = manual_client_with_link(api)
    other_owner = make_user(telegram_id=next(_ids))
    make_workspace(owner=other_owner)
    other_api = login(other_owner.telegram_id)
    assert other_api.get(f"/api/v1/barber/clients/{client_id}").status_code == 404
    assert other_api.post(f"/api/v1/barber/clients/{client_id}/link").status_code == 404
    assert other_api.post(f"/api/v1/barber/clients/{client_id}/block").status_code == 404
