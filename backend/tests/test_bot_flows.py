"""Сценарии бота (flows.py): маршрутизация /start, язык, контакт, приглашения, ссылки барберов."""

from __future__ import annotations

import itertools
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.bot import flows
from apps.bot.replies import ButtonKind
from apps.bot.texts import t
from apps.clients.models import Client
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile, normalize_phone
from apps.workspaces.invites import create_invite
from apps.workspaces.models import Invite, Workspace, WorkspaceStatus

pytestmark = pytest.mark.django_db

CTX = flows.BotContext(bot_username="BarberOSBot")
_ids = itertools.count(7_000_001)


def new_profile(username: str = "", language_code: str = "ru") -> BotUserProfile:
    return BotUserProfile(id=next(_ids), first_name="Тимур", username=username, language_code=language_code)


def known_user(profile: BotUserProfile, *, with_phone: bool = False) -> TelegramUser:
    """Пользователь, который уже выбрал язык (и, если нужно, отправил контакт)."""
    user = TelegramUser.objects.create(
        telegram_id=profile.id,
        first_name=profile.first_name,
        username=profile.username,
        language_chosen_at=timezone.now(),
    )
    if with_phone:
        user.phone, user.phone_verified_at = f"+99890{profile.id}", timezone.now()
        user.save()
    return user


def send_own_contact(profile: BotUserProfile, phone: str = "998901234567") -> list:
    return flows.handle_contact(profile, profile.id, phone, CTX)


def texts_of(replies: list) -> list[str]:
    return [reply.text for reply in replies]


@pytest.fixture
def active_barber(make_user, make_workspace):  # type: ignore[no-untyped-def]
    def factory(name: str = "Азиз Каримов") -> Workspace:
        workspace = make_workspace(owner=make_user(), status=WorkspaceStatus.ACTIVE)
        Workspace.objects.filter(pk=workspace.pk).update(display_name=name)
        workspace.refresh_from_db()
        return workspace

    return factory


# --- Язык и незнакомец ----------------------------------------------------------------


def test_first_start_asks_language_then_shows_info_block(settings) -> None:  # type: ignore[no-untyped-def]
    settings.ADMIN_CONTACT_USERNAME = "barberos_admin"
    profile = new_profile()

    first = flows.handle_start(profile, "", CTX)
    assert texts_of(first) == [t("choose_language", "ru")]

    after_choice = flows.handle_language_choice(profile, "uz", CTX)
    assert texts_of(after_choice) == [t("language_saved", "uz"), t("info_block", "uz")]
    master_button = after_choice[1].buttons[0][0]
    assert master_button.kind is ButtonKind.URL and master_button.value == "https://t.me/barberos_admin"


def test_language_choice_continues_the_link_that_was_opened(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber()
    profile = new_profile()
    flows.handle_start(profile, f"b_{barber.slug}", CTX)

    replies = flows.handle_language_choice(profile, "ru", CTX)
    assert replies[-1].request_contact_button  # сразу просит контакт для записи к этому барберу


def test_unknown_language_is_ignored() -> None:
    assert flows.handle_language_choice(new_profile(), "en", CTX) == []


def test_malformed_payload_is_treated_as_plain_start() -> None:
    profile = new_profile()
    known_user(profile)
    replies = flows.handle_start(profile, "b_<script>", CTX)
    assert texts_of(replies) == [t("info_block", "ru")]


# --- Контакт ---------------------------------------------------------------------------


def test_foreign_contact_is_rejected() -> None:
    profile = new_profile()
    known_user(profile)
    replies = flows.handle_contact(profile, contact_owner_telegram_id=999, phone="998901112233", ctx=CTX)
    assert texts_of(replies) == [t("contact_not_own", "ru")]
    assert not TelegramUser.objects.get(telegram_id=profile.id).phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("998901234567", "+998901234567"), ("+998 90 123-45-67", "+998901234567"), ("12345", None), ("", None)],
)
def test_phone_normalization(raw: str, expected: str | None) -> None:
    assert normalize_phone(raw) == expected


# --- Приглашение барбера ------------------------------------------------------------


def test_invite_registration_asks_contact_then_creates_cabinet() -> None:
    invite = create_invite(created_by_telegram_id=None)
    profile = new_profile(username="Aziz_Barber")
    known_user(profile)

    ask = flows.handle_start(profile, invite.start_payload, CTX)
    assert ask[0].request_contact_button
    assert not Workspace.objects.exists()

    done = send_own_contact(profile)
    assert "14 дней бесплатно" in done[-1].text
    workspace = Workspace.objects.get(owner__telegram_id=profile.id)
    assert workspace.slug == "aziz_barber"
    # пробный период (D51): кабинет сразу активен на 14 дней на тарифе 1
    assert workspace.status == WorkspaceStatus.ACTIVE and workspace.plan is not None
    assert workspace.plan.code == "TARIFF_1"
    assert workspace.active_until is not None
    assert 13 <= (workspace.active_until - timezone.now()).days <= 14
    assert Invite.objects.get().used_at is not None


def test_invite_is_single_use() -> None:
    invite = create_invite(created_by_telegram_id=None)
    first, second = new_profile(), new_profile()
    known_user(first, with_phone=True)
    known_user(second, with_phone=True)

    flows.handle_start(first, invite.start_payload, CTX)
    replies = flows.handle_start(second, invite.start_payload, CTX)
    assert texts_of(replies) == [t("invite_used", "ru")]
    assert Workspace.objects.count() == 1


def test_expired_and_unknown_invites_are_rejected_before_asking_contact() -> None:
    invite = create_invite(created_by_telegram_id=None)
    Invite.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    profile = new_profile()
    known_user(profile)

    assert texts_of(flows.handle_start(profile, invite.start_payload, CTX)) == [t("invite_expired", "ru")]
    assert texts_of(flows.handle_start(profile, "inv_nonexistent", CTX)) == [t("invite_not_found", "ru")]


def test_existing_barber_cannot_take_second_cabinet(make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    profile = new_profile()
    user = known_user(profile, with_phone=True)
    make_workspace(owner=user)
    invite = create_invite(created_by_telegram_id=None)
    assert texts_of(flows.handle_start(profile, invite.start_payload, CTX)) == [t("invite_already_barber", "ru")]


# --- Клиент и ссылка барбера ------------------------------------------------------


def test_client_link_asks_contact_then_shows_card_and_creates_client(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber()
    profile = new_profile()
    known_user(profile)

    ask = flows.handle_start(profile, f"b_{barber.slug}", CTX)
    assert "Азиз Каримов" in ask[0].text and ask[0].request_contact_button

    card = send_own_contact(profile)
    assert card[0].remove_keyboard
    assert card[-1].text.startswith(t("barber_card", "ru", name="Азиз Каримов"))
    with tenant.tenant_context(barber.id):
        client = Client.objects.get()
    assert client.telegram_user.telegram_id == profile.id
    assert client.phone == "+998901234567"


def test_link_of_not_yet_active_barber(make_workspace) -> None:  # type: ignore[no-untyped-def]
    barber = make_workspace()  # ожидает активации
    profile = new_profile()
    known_user(profile, with_phone=True)
    assert texts_of(flows.handle_start(profile, f"b_{barber.slug}", CTX)) == [t("barber_not_open", "ru")]


def test_unknown_and_stopped_barber_links(make_workspace) -> None:  # type: ignore[no-untyped-def]
    stopped = make_workspace(status=WorkspaceStatus.STOPPED)
    profile = new_profile()
    known_user(profile, with_phone=True)
    assert texts_of(flows.handle_start(profile, "b_nobody_here", CTX)) == [t("link_not_found", "ru")]
    assert texts_of(flows.handle_start(profile, f"b_{stopped.slug}", CTX)) == [t("barber_unavailable", "ru")]


def test_barber_opening_own_link(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber()
    owner = barber.owner
    profile = BotUserProfile(id=owner.telegram_id, first_name="Азиз")
    TelegramUser.objects.filter(pk=owner.pk).update(language_chosen_at=timezone.now())
    assert texts_of(flows.handle_start(profile, f"b_{barber.slug}", CTX)) == [t("own_link", "ru")]


def test_blocked_client_cannot_book(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber()
    profile = new_profile()
    user = known_user(profile, with_phone=True)
    with tenant.tenant_context(barber.id):
        Client.objects.create(telegram_user=user, name="Тимур", is_blocked=True)
    assert texts_of(flows.handle_start(profile, f"b_{barber.slug}", CTX)) == [t("client_blocked", "ru")]


def test_client_of_two_barbers_chooses_who_to_book(active_barber) -> None:  # type: ignore[no-untyped-def]
    first, second = active_barber("Азиз"), active_barber("Шахзод")
    profile = new_profile()
    known_user(profile, with_phone=True)
    flows.handle_start(profile, f"b_{first.slug}", CTX)
    flows.handle_start(profile, f"b_{second.slug}", CTX)

    home = flows.handle_start(profile, "", CTX)
    assert texts_of(home) == [t("choose_barber", "ru")]
    choices = [row[0] for row in home[0].buttons]
    assert [button.text for button in choices] == ["Азиз", "Шахзод"]

    picked = flows.handle_pick_barber(profile, second.slug, CTX)
    assert "Шахзод" in picked[0].text


def test_barber_name_is_html_escaped(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber('<a href="https://evil">Азиз</a>')
    profile = new_profile()
    known_user(profile, with_phone=True)
    text = flows.handle_start(profile, f"b_{barber.slug}", CTX)[0].text
    assert "<a href" not in text and "&lt;a href" in text


def test_book_button_opens_mini_app_when_configured(active_barber, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MINI_APP_URL = "https://app.barberos.test/"
    barber = active_barber()
    profile = new_profile()
    known_user(profile, with_phone=True)
    button = flows.handle_start(profile, f"b_{barber.slug}", CTX)[0].buttons[0][0]
    assert button.kind is ButtonKind.WEB_APP
    assert button.value == f"https://app.barberos.test/?mode=client&barber={barber.slug}"


# --- Домашние экраны -------------------------------------------------------------------


def test_active_barber_home_shows_client_link(active_barber) -> None:  # type: ignore[no-untyped-def]
    barber = active_barber()
    TelegramUser.objects.filter(pk=barber.owner_id).update(language_chosen_at=timezone.now())
    profile = BotUserProfile(id=barber.owner.telegram_id, first_name="Азиз")
    text = flows.handle_start(profile, "", CTX)[0].text
    assert f"https://t.me/BarberOSBot?start=b_{barber.slug}" in text


def test_admin_home(settings) -> None:  # type: ignore[no-untyped-def]
    profile = new_profile()
    settings.ADMIN_TELEGRAM_IDS = frozenset({profile.id})
    known_user(profile)
    assert texts_of(flows.handle_start(profile, "", CTX))[0] == t("admin_home", "ru")


# --- Изоляция карточек клиентов -------------------------------------------------------


def test_client_reads_only_own_cards_across_barbers(active_barber, make_user) -> None:  # type: ignore[no-untyped-def]
    first, second = active_barber(), active_barber()
    me, stranger = make_user(), make_user()
    with tenant.tenant_context(first.id):
        Client.objects.create(telegram_user=me, name="Я")
        Client.objects.create(telegram_user=stranger, name="Чужой")
    with tenant.tenant_context(second.id):
        Client.objects.create(telegram_user=me, name="Я")

    with tenant.own_records_context(me.id):
        visible = list(Client.all_tenants.values_list("telegram_user_id", flat=True))
    assert visible == [me.id, me.id]


# --- Список барберов и кнопка меню Telegram -----------------------------------------


def test_choosing_barber_opens_mini_app_directly(active_barber, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MINI_APP_URL = "https://app.barberos.test/"
    first, second = active_barber("Азиз"), active_barber("Шахзод")
    profile = new_profile()
    known_user(profile, with_phone=True)
    flows.handle_start(profile, f"b_{first.slug}", CTX)
    flows.handle_start(profile, f"b_{second.slug}", CTX)

    choices = [row[0] for row in flows.handle_start(profile, "", CTX)[0].buttons]
    assert [button.kind for button in choices] == [ButtonKind.WEB_APP, ButtonKind.WEB_APP]
    assert choices[1].value == f"https://app.barberos.test/?mode=client&barber={second.slug}"


def test_menu_button_depends_on_role(active_barber, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MINI_APP_URL = "https://app.barberos.test/"
    stranger = new_profile()
    known_user(stranger)
    assert flows.menu_button_for(stranger) is None  # без роли — обычное меню команд

    client = new_profile()
    known_user(client, with_phone=True)
    button = flows.menu_button_for(client)
    assert button is not None and button.text == t("btn_cabinet", "ru") and button.url.endswith("mode=client")

    barber = active_barber()
    barber_button = flows.menu_button_for(BotUserProfile(id=barber.owner.telegram_id))
    assert barber_button is not None and barber_button.url.endswith("mode=barber")

    admin = new_profile()
    known_user(admin)
    settings.ADMIN_TELEGRAM_IDS = frozenset({admin.id})
    admin_button = flows.menu_button_for(admin)
    assert (
        admin_button is not None
        and admin_button.text == t("btn_admin", "ru")
        and admin_button.url.endswith("mode=admin")
    )

    settings.MINI_APP_URL = ""
    assert flows.menu_button_for(admin) is None
