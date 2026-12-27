"""Барбершоп (раздел 3.16): приглашения, лимит, подписка шопа, уход барбера, список барберов, ссылка s_."""

from __future__ import annotations

import itertools
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from apps.bot import flows
from apps.catalog.models import Service
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.schedule.models import TimeOff, WorkPattern
from apps.workspaces.invites import InviteError, create_invite, redeem_invite
from apps.workspaces.models import InviteKind, Plan, PlanCode, Shop, Workspace, WorkspaceStatus

pytestmark = pytest.mark.django_db

ADMIN_ID = 7_800_001
CTX = flows.BotContext(bot_username="BarberOSBot")
_ids = itertools.count(7_800_100)
_hours = itertools.count(0, 2)


def person(verified: bool = True) -> TelegramUser:
    return TelegramUser.objects.create(
        telegram_id=next(_ids),
        first_name="Тест",
        phone="+998901112233" if verified else "",
        phone_verified_at=timezone.now() if verified else None,
    )


def token_of(created) -> str:  # type: ignore[no-untyped-def]
    return created.start_payload.removeprefix("inv_")


@pytest.fixture
def admin(settings, login):  # type: ignore[no-untyped-def]
    settings.ADMIN_TELEGRAM_IDS = frozenset({ADMIN_ID})
    settings.TELEGRAM_BOT_USERNAME = "BarberOSBot"
    settings.MINI_APP_URL = "https://example.test/app/"
    for code, prepayment in ((PlanCode.TARIFF_1, False), (PlanCode.SHOP_1, False), (PlanCode.SHOP_2, True)):
        Plan.objects.get_or_create(code=code, defaults={"name": code, "has_prepayment": prepayment})
    return login(ADMIN_ID)


def new_shop(max_barbers: int = 3) -> tuple[Shop, Workspace]:
    owner = person()
    redeem_invite(token_of(create_invite(ADMIN_ID, kind=InviteKind.SHOP, max_barbers=max_barbers)), owner)
    shop = Shop.objects.get(owner=owner)
    return shop, Workspace.objects.get(owner=owner)


def join(shop: Shop) -> Workspace:
    barber = person()
    redeem_invite(token_of(create_invite(ADMIN_ID, shop=shop)), barber)
    return Workspace.objects.get(owner=barber)


def open_for_booking(workspace: Workspace, price: int, *, days_off: int = 0) -> None:
    """Работает каждый день 10–20, одна услуга; days_off ближайших дней — выходные (меньше свободных окон)."""
    with tenant.tenant_context(workspace.id):
        for weekday in range(7):
            WorkPattern.objects.create(weekday=weekday, start_time=time(10), end_time=time(20))
        Service.objects.create(name="Стрижка", price=price, duration_min=60)
        if days_off:
            today = date.today()
            TimeOff.objects.create(starts_on=today, ends_on=today + timedelta(days=days_off - 1))


def test_shop_invite_creates_shop_and_owner_cabinet_and_limit_holds(admin) -> None:  # type: ignore[no-untyped-def]
    response = admin.post("/api/v1/admin/invites", {"kind": "shop"}, format="json")
    assert response.status_code == 400  # без лимита барберов шоп не создать

    shop, owner_ws = new_shop(max_barbers=2)
    assert owner_ws.shop == shop and owner_ws.is_shop_owner and shop.slug != owner_ws.slug
    member = join(shop)
    assert member.shop == shop and not member.is_shop_owner

    with pytest.raises(InviteError):  # 2 из 2: третьего не пригласить
        create_invite(ADMIN_ID, shop=shop)
    full = admin.post("/api/v1/admin/invites", {"shop_id": str(shop.id)}, format="json")
    assert full.json()["error"]["code"] == "shop_full"

    raised = admin.patch(f"/api/v1/admin/shops/{shop.id}", {"max_barbers": 3}, format="json")
    assert raised.status_code == 200 and raised.json()["max_barbers"] == 3
    assert admin.post("/api/v1/admin/invites", {"shop_id": str(shop.id)}, format="json").status_code == 201


def test_invite_redeemed_after_shop_filled_up_is_refused(admin) -> None:  # type: ignore[no-untyped-def]
    shop, _ = new_shop(max_barbers=2)
    first, second = create_invite(ADMIN_ID, shop=shop), create_invite(ADMIN_ID, shop=shop)
    redeem_invite(token_of(first), person())
    with pytest.raises(InviteError) as error:
        redeem_invite(token_of(second), person())
    assert error.value.reason == "shop_full"


def test_shop_subscription_is_managed_by_owner_and_copied_to_barbers(admin) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    # пробный период шопа (D51): владелец сразу активен на тарифе шопа, мастер получает то же
    assert owner_ws.status == WorkspaceStatus.ACTIVE and owner_ws.plan is not None and owner_ws.plan.code == "SHOP_1"
    member = join(shop)
    assert member.status == WorkspaceStatus.ACTIVE and member.active_until == owner_ws.active_until

    own = admin.post(f"/api/v1/admin/barbers/{member.id}/extend", {"months": 1}, format="json")
    assert own.json()["error"]["code"] == "managed_by_shop"
    done = admin.post(f"/api/v1/admin/barbers/{owner_ws.id}/extend", {"months": 1}, format="json")
    assert done.status_code == 200, done.content
    member.refresh_from_db()
    owner_ws.refresh_from_db()
    assert member.active_until == owner_ws.active_until
    assert owner_ws.active_until is not None and (owner_ws.active_until - timezone.now()).days >= 40

    late = join(shop)  # пришёл позже — сразу с подпиской шопа
    assert late.status == WorkspaceStatus.ACTIVE and late.active_until == owner_ws.active_until


def test_shop_price_counts_barbers_over_five(admin) -> None:  # type: ignore[no-untyped-def]
    from decimal import Decimal

    from apps.workspaces.shops import monthly_price

    Plan.objects.filter(code="SHOP_1").update(price=Decimal(350000))
    shop, _ = new_shop(max_barbers=5)
    assert monthly_price(shop) == Decimal(350000)
    Shop.objects.filter(pk=shop.pk).update(max_barbers=7)
    shop.refresh_from_db()
    assert monthly_price(shop) == Decimal(420000)  # 2 мастера сверх пяти по 35 000
    body = admin.get(f"/api/v1/admin/shops/{shop.id}").json()
    assert body["monthly_price"] == "420000.00"


def test_owner_manages_shop_and_others_do_not_see_it(admin, login) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    assert owner_ws.owner is not None and member.owner is not None
    owner_api, member_api = login(owner_ws.owner.telegram_id), login(member.owner.telegram_id)

    assert member_api.get("/api/v1/barber/shop").status_code == 404
    assert login(owner_ws.owner.telegram_id).get("/api/v1/auth/me").json()["roles"]["barber"]["shop"]["is_owner"]

    body = owner_api.get("/api/v1/barber/shop").json()
    assert [row["is_owner"] for row in body["barbers"]] == [True, False]
    assert body["link"] == f"https://t.me/BarberOSBot?start=s_{shop.slug}"
    toggled = owner_api.patch("/api/v1/barber/shop", {"notify_other_bookings": True}, format="json")
    assert toggled.json()["notify_other_bookings"] is True
    renamed = owner_api.patch(
        "/api/v1/barber/shop",
        {"slug": "Gold_Cuts", "display_name": "Gold Cuts", "description": "Центр", "address": "Чиланзар 5"},
        format="json",
    ).json()
    assert renamed["link"] == "https://t.me/BarberOSBot?start=s_gold_cuts"
    assert (renamed["display_name"], renamed["address"]) == ("Gold Cuts", "Чиланзар 5")
    taken = owner_api.patch("/api/v1/barber/shop", {"slug": member.slug}, format="json")
    assert taken.status_code == 400  # адрес барбера занят: общее пространство имён
    assert owner_api.patch("/api/v1/barber/shop", {"display_name": " "}, format="json").status_code == 400
    assert owner_api.post("/api/v1/barber/shop/invites").status_code == 201

    own = owner_api.post(f"/api/v1/barber/shop/barbers/{owner_ws.id}/remove")
    assert own.json()["error"]["code"] == "cannot_remove_owner"


def test_barber_leaves_shop_history_stays(admin, login) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    former = member.owner
    assert owner_ws.owner is not None and former is not None
    with tenant.tenant_context(member.id):
        Service.objects.create(name="Стрижка", price=100000, duration_min=60)

    response = login(owner_ws.owner.telegram_id).post(f"/api/v1/barber/shop/barbers/{member.id}/remove")
    assert response.status_code == 200, response.content
    assert len(response.json()["barbers"]) == 1

    member.refresh_from_db()
    assert member.owner is None and member.shop == shop and member.status == WorkspaceStatus.STOPPED
    with tenant.tenant_context(member.id):
        assert Service.objects.count() == 1  # история и данные остались у шопа
    assert login(former.telegram_id).get("/api/v1/barber/profile").status_code == 403  # доступа больше нет
    assert join(shop).shop == shop  # место освободилось

    # через месяц кабинет ушедшего барбера не попадает в очередь на удаление
    from apps.adminpanel.jobs import run_subscription_jobs

    run_subscription_jobs(timezone.now() + timedelta(days=30))
    member.refresh_from_db()
    assert member.status == WorkspaceStatus.STOPPED


def test_client_sees_barbers_sorted_by_free_time_with_from_price(admin, login) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    busy, free = join(shop), join(shop)
    for workspace in (owner_ws, busy, free):
        Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.ACTIVE)
    open_for_booking(owner_ws, 90000, days_off=2)
    open_for_booking(busy, 50000, days_off=4)
    open_for_booking(free, 70000)

    client = person()
    body = login(client.telegram_id).get(f"/api/v1/client/shops/{shop.slug}").json()
    assert [row["slug"] for row in body["barbers"]] == [free.slug, owner_ws.slug, busy.slug]
    assert [row["from_price"] for row in body["barbers"]] == ["70000.00", "90000.00", "50000.00"]
    assert body["from_price"] == "50000.00"


def test_shop_link_in_bot_asks_phone_then_opens_barber_list(admin) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    Workspace.objects.filter(pk=owner_ws.pk).update(status=WorkspaceStatus.ACTIVE)
    stranger = person(verified=False)
    profile = BotUserProfile(id=stranger.telegram_id, first_name="Тест", language_code="ru")
    TelegramUser.objects.filter(pk=stranger.pk).update(language_chosen_at=timezone.now())

    ask = flows.handle_start(profile, f"s_{shop.slug}", CTX)
    assert ask[0].request_contact_button
    stranger.refresh_from_db()
    assert stranger.pending_start_payload == f"s_{shop.slug}"

    TelegramUser.objects.filter(pk=stranger.pk).update(phone="+998901112233", phone_verified_at=timezone.now())
    card = flows.handle_start(profile, f"s_{shop.slug}", CTX)
    assert f"shop={shop.slug}" in card[0].buttons[0][0].value


def test_shop_web_page_lists_barbers_with_from_price(admin, client) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    for workspace in (owner_ws, member):
        Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.ACTIVE)
    open_for_booking(owner_ws, 90000, days_off=3)
    open_for_booking(member, 60000)

    page = client.get(f"/{shop.slug}")
    assert page.status_code == 200
    html = page.content.decode()
    assert f"start=s_{shop.slug}" in html and "от 60\u00a0000\u00a0сум" in html
    assert html.index(f'href="/{member.slug}"') < html.index(f'href="/{owner_ws.slug}"')  # свободнее — выше

    Workspace.objects.filter(pk=owner_ws.pk).update(theme="dawn")
    Shop.objects.filter(pk=shop.pk).update(photo="shops/cover.jpg")
    html = client.get(f"/{shop.slug}").content.decode()
    assert 'data-theme="dawn"' in html and "/media/shops/cover.jpg" in html  # вид и обложка салона

    Workspace.objects.filter(pk=owner_ws.pk).update(status=WorkspaceStatus.STOPPED)
    assert client.get(f"/{shop.slug}").status_code == 404  # подписка шопа остановлена


# --- Сводка владельца, расходы шопа, базы клиентов (шаг 5) ---------------------------------


def served(
    workspace: Workspace, name: str, amount: int, *, cancelled: bool = False, start: datetime | None = None
) -> None:
    """Вчерашний визит клиента: завершён и оплачен наличными, либо отменён клиентом."""
    from apps.booking.models import Appointment, AppointmentStatus, Party
    from apps.clients.models import Client
    from apps.finance.models import MoneyEntry, MoneyKind, MoneyMethod

    start = start or timezone.now() - timedelta(days=1, hours=next(_hours))  # визиты барбера не пересекаются
    with tenant.tenant_context(workspace.id):
        service = Service.objects.first() or Service.objects.create(name="Стрижка", price=amount, duration_min=60)
        client = Client.objects.create(name=name, phone="+998900000000")
        appointment = Appointment.objects.create(
            client=client,
            service=service,
            service_name=service.name,
            price=amount,
            duration_min=60,
            start_at=start,
            end_at=start + timedelta(hours=1),
            blocked_from=start,
            blocked_to=start + timedelta(hours=1),
            status=AppointmentStatus.CANCELLED if cancelled else AppointmentStatus.COMPLETED,
            created_by=Party.CLIENT,
            cancelled_by=Party.CLIENT if cancelled else "",
        )
        if not cancelled:
            MoneyEntry.objects.create(
                appointment=appointment,
                kind=MoneyKind.PAYMENT,
                method=MoneyMethod.CASH,
                amount=amount,
                occurred_at=start,
            )


def test_owner_report_sums_barbers_shop_expenses_and_leaders(admin, login) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    assert owner_ws.owner is not None and member.owner is not None
    served(owner_ws, "Акмал", 100000)
    served(member, "Бобур", 80000)
    served(member, "Сардор", 70000)
    served(member, "Тимур", 50000, cancelled=True)
    owner_api = login(owner_ws.owner.telegram_id)

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    rent = owner_api.post(
        "/api/v1/barber/shop/expenses", {"amount": "30000", "category": "rent", "occurred_on": yesterday}, format="json"
    )
    assert rent.status_code == 201, rent.content

    period = {"date_from": (date.today() - timedelta(days=7)).isoformat(), "date_to": date.today().isoformat()}
    report = owner_api.get("/api/v1/barber/shop/analytics", period).json()
    totals = report["totals"]
    assert totals["income"] == "250000.00" and totals["shop_expenses"] == "30000.00"
    assert totals["profit"] == "220000.00"
    assert totals["completed"] == 3 and totals["cancelled"] == 1 and totals["clients"] == 3
    assert report["leaders"] == {"clients": str(member.id), "income": str(member.id), "cancelled": str(member.id)}
    assert len(owner_api.get("/api/v1/barber/shop/expenses", period).json()) == 1

    # Барберу шопа ни сводки, ни расходов шопа не видно.
    member_api = login(member.owner.telegram_id)
    assert member_api.get("/api/v1/barber/shop/analytics", period).status_code == 404
    assert member_api.delete(f"/api/v1/barber/shop/expenses/{rent.json()['id']}").status_code == 404


def test_barber_exports_own_base_owner_sees_whole_shop(admin, login, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from apps.clients import export

    sent: list[tuple[int, str, bytes]] = []

    def fake_send(chat_id: int, filename: str, data: bytes, **_: object) -> dict[str, bool]:
        sent.append((chat_id, filename, data))
        return {"ok": True}

    monkeypatch.setattr(export, "send_document", fake_send)
    shop, owner_ws = new_shop()
    member = join(shop)
    assert owner_ws.owner is not None and member.owner is not None
    served(owner_ws, "Акмал", 100000)
    served(member, "Бобур", 80000)

    member_api = login(member.owner.telegram_id)
    mine = member_api.post("/api/v1/barber/clients/export")
    assert mine.status_code == 202 and mine.json()["clients"] == 1
    assert sent[-1][0] == member.owner.telegram_id
    assert member_api.get("/api/v1/barber/shop/clients").status_code == 404

    owner_api = login(owner_ws.owner.telegram_id)
    whole = owner_api.get("/api/v1/barber/shop/clients").json()
    assert {(row["barber"], row["name"], row["visits"]) for row in whole["results"]} == {
        (owner_ws.display_name, "Акмал", 1),
        (member.display_name, "Бобур", 1),
    }
    assert owner_api.post("/api/v1/barber/shop/clients/export").json()["clients"] == 2
    assert owner_api.get("/api/v1/barber/clients").json()["count"] == 1  # своя база — отдельно


# --- Уведомления владельцу (шаг 6) -----------------------------------------------------------


def test_owner_gets_other_barbers_bookings_only_when_enabled(admin, login) -> None:  # type: ignore[no-untyped-def]
    from apps.notifications.models import Notification, NotificationKind

    shop, owner_ws = new_shop()
    member = join(shop)
    for workspace in (owner_ws, member):
        Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.ACTIVE)
    open_for_booking(member, 60000)
    client_api = login(person().telegram_id)

    def book(hour: int) -> None:
        with tenant.tenant_context(member.id):
            service = Service.objects.get()
        tomorrow = date.today() + timedelta(days=2)
        start = timezone.make_aware(
            datetime.combine(tomorrow, time(hour)), timezone=ZoneInfo(member.timezone)
        ).isoformat()
        response = client_api.post(
            f"/api/v1/client/barbers/{member.slug}/appointments",
            {"service_id": str(service.id), "start_at": start},
            format="json",
            HTTP_IDEMPOTENCY_KEY=f"shop-booking-{hour}",
        )
        assert response.status_code == 201, response.content

    owner_kind = NotificationKind.SHOP_NEW_APPOINTMENT
    book(11)
    assert not Notification.objects.filter(kind=owner_kind).exists()  # по умолчанию выключено

    Shop.objects.filter(pk=shop.pk).update(notify_other_bookings=True)
    book(14)
    notice = Notification.objects.get(kind=owner_kind)
    assert owner_ws.owner is not None and notice.chat_id == owner_ws.owner.telegram_id
    assert member.display_name in notice.text


def test_morning_shop_summary_for_yesterday_once(admin) -> None:  # type: ignore[no-untyped-def]
    from apps.finance.shop_summary import send_shop_summaries
    from apps.notifications.models import Notification, NotificationKind

    shop, owner_ws = new_shop()
    Workspace.objects.filter(pk=owner_ws.pk).update(status=WorkspaceStatus.ACTIVE)
    tz = ZoneInfo(owner_ws.timezone)
    today = timezone.now().astimezone(tz).date()
    yesterday = today - timedelta(days=1)
    # поздний визит (21:30) тоже попадает в сводку
    served(owner_ws, "Акмал", 100000, start=datetime.combine(yesterday, time(21, 30), tzinfo=tz))
    morning = datetime.combine(today, time(9, 30), tzinfo=tz)

    assert send_shop_summaries(datetime.combine(today, time(8), tzinfo=tz)) == 0  # рано
    assert send_shop_summaries(morning) == 1
    assert send_shop_summaries(morning) == 0  # второй раз за день — нет
    assert "100\u00a0000" in Notification.objects.get(kind=NotificationKind.SHOP_SUMMARY).text

    Shop.objects.filter(pk=shop.pk).update(notify_summary=False)
    Notification.objects.all().delete()
    assert send_shop_summaries(morning) == 0  # владелец выключил


# --- Прежние адреса (этап 15, D54) ----------------------------------------------------------


def test_old_barber_and_shop_links_keep_working(admin, login, client) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    open_for_booking(member, 60000)
    assert owner_ws.owner is not None and member.owner is not None
    owner_api, member_api = login(owner_ws.owner.telegram_id), login(member.owner.telegram_id)
    old_barber, old_shop = member.slug, shop.slug

    assert member_api.patch("/api/v1/barber/profile", {"slug": "new_barber"}, format="json").status_code == 200
    assert owner_api.patch("/api/v1/barber/shop", {"slug": "new_shop"}, format="json").status_code == 200

    # сайт: старый адрес навсегда перенаправляет на новый, ?lang сохраняется
    moved = client.get(f"/{old_barber}?lang=uz")
    assert moved.status_code == 301 and moved["Location"] == "/new_barber?lang=uz"
    assert client.get(f"/{old_shop}")["Location"] == "/new_shop"
    # бот и Mini App находят мастера и шоп по старому адресу
    visitor = person()
    profile = BotUserProfile(id=visitor.telegram_id, first_name="Тест", language_code="ru")
    TelegramUser.objects.filter(pk=visitor.pk).update(language_chosen_at=timezone.now())
    card = flows.handle_start(profile, f"b_{old_barber}", CTX)
    assert "barber=new_barber" in card[0].buttons[0][0].value
    assert "shop=new_shop" in flows.handle_start(profile, f"s_{old_shop}", CTX)[0].buttons[0][0].value
    assert login(visitor.telegram_id).get(f"/api/v1/client/barbers/{old_barber}").status_code == 200

    # чужой прежний адрес занять нельзя, свой — можно (перенаправление тогда исчезает)
    assert owner_api.patch("/api/v1/barber/profile", {"slug": old_barber}, format="json").status_code == 400
    assert member_api.patch("/api/v1/barber/profile", {"slug": old_barber}, format="json").status_code == 200
    assert client.get(f"/{old_barber}").status_code == 200
    assert client.get("/new_barber")["Location"] == f"/{old_barber}"


# --- Статистика ссылки (этап 16, D55) -------------------------------------------------------


def test_link_stats_count_opens_registrations_and_bookings(admin, login, client) -> None:  # type: ignore[no-untyped-def]
    shop, owner_ws = new_shop()
    member = join(shop)
    for workspace in (owner_ws, member):
        Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.ACTIVE)
    open_for_booking(member, 60000)
    browser = {"HTTP_USER_AGENT": "Mozilla/5.0 (iPhone)"}

    # сайт: один посетитель дважды — одно открытие; превью ссылки в Telegram не считается
    client.get(f"/{member.slug}", **browser)
    client.get(f"/{member.slug}", **browser)
    client.get(f"/{member.slug}", HTTP_USER_AGENT="TelegramBot (like TwitterBot)")
    client.get(f"/{shop.slug}", **browser)
    # бот: новый человек открыл ссылку, поделился номером и записался сам
    newcomer = person(verified=False)
    profile = BotUserProfile(id=newcomer.telegram_id, first_name="Тест", language_code="ru")
    TelegramUser.objects.filter(pk=newcomer.pk).update(language_chosen_at=timezone.now())
    flows.handle_start(profile, f"b_{member.slug}", CTX)
    flows.handle_contact(profile, newcomer.telegram_id, "+998901234567", CTX)
    with tenant.tenant_context(member.id):
        service = Service.objects.get()
    start = timezone.localtime(timezone.now() + timedelta(days=2), ZoneInfo(member.timezone)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    booked = login(newcomer.telegram_id).post(
        f"/api/v1/client/barbers/{member.slug}/appointments",
        {"service_id": str(service.id), "start_at": start.isoformat()},
        format="json",
    )
    assert booked.status_code == 201, booked.json()

    assert member.owner is not None and owner_ws.owner is not None
    today = date.today().isoformat()
    period = {"date_from": today, "date_to": (date.today() + timedelta(days=3)).isoformat()}
    stats = login(member.owner.telegram_id).get("/api/v1/barber/analytics", period).json()["link"]
    assert stats == {"opened": 2, "registered": 1, "booked": 1}
    report = login(owner_ws.owner.telegram_id).get("/api/v1/barber/shop/analytics", period).json()
    assert report["shop_link"] == {"opened": 1, "registered": 0, "booked": 0}
    assert next(row for row in report["barbers"] if row["slug"] == member.slug)["link"]["opened"] == 2


# --- Владелец управляет мастерами (этап 17, D56) --------------------------------------------


def test_owner_manages_member_services_schedule_and_bookings(admin, login) -> None:  # type: ignore[no-untyped-def]
    from apps.audit.models import AuditEvent
    from apps.notifications.models import Notification, NotificationKind

    shop, owner_ws = new_shop()
    member = join(shop)
    for workspace in (owner_ws, member):
        Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.ACTIVE)
    assert owner_ws.owner is not None and member.owner is not None
    owner = login(owner_ws.owner.telegram_id)
    acting = {"HTTP_X_SHOP_BARBER": str(member.id)}

    # услуги, график и выходные мастера — в его кабинете, не в кабинете владельца
    service = owner.post(
        "/api/v1/barber/services", {"name": "Фейд", "price": "80000", "duration_min": 60}, format="json", **acting
    ).json()
    week = {"days": [{"weekday": day, "start_time": "10:00", "end_time": "20:00"} for day in range(7)]}
    assert owner.put("/api/v1/barber/schedule", week, format="json", **acting).status_code == 200
    day_off = (date.today() + timedelta(days=5)).isoformat()
    assert (
        owner.post(
            "/api/v1/barber/time-off", {"starts_on": day_off, "ends_on": day_off}, format="json", **acting
        ).status_code
        == 201
    )
    assert [row["name"] for row in login(member.owner.telegram_id).get("/api/v1/barber/services").json()] == ["Фейд"]
    assert owner.get("/api/v1/barber/services").json() == []

    # запись клиента к мастеру
    client = owner.post("/api/v1/barber/clients", {"name": "Акмал"}, format="json", **acting).json()
    start = timezone.localtime(timezone.now() + timedelta(days=2), ZoneInfo(member.timezone)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    booked = owner.post(
        "/api/v1/barber/appointments",
        {"client_id": client["id"], "service_id": service["id"], "start_at": start.isoformat()},
        format="json",
        HTTP_IDEMPOTENCY_KEY="owner-books-member-0001",
        **acting,
    )
    assert booked.status_code == 201, booked.json()

    # мастеру — одно сообщение на раздел; в журнале — кто менял
    kinds = Notification.objects.filter(recipient=member.owner, kind=NotificationKind.SHOP_OWNER_CHANGED)
    assert kinds.count() == 5  # услуги, график, выходные, клиенты, записи
    assert "услуги" in kinds.get(dedupe_key__contains=":services:").text
    owner.post(
        "/api/v1/barber/services", {"name": "Борода", "price": "40000", "duration_min": 30}, format="json", **acting
    )
    assert kinds.count() == 5  # вторая правка услуг за 10 минут — без нового сообщения
    assert AuditEvent.objects.filter(workspace_id=member.id, actor_telegram_id=owner_ws.owner.telegram_id).exists()

    # профиль мастера — только чтение; чужой мастер и сам мастер — нельзя
    assert owner.get("/api/v1/barber/profile", **acting).json()["slug"] == member.slug
    assert owner.patch("/api/v1/barber/profile", {"display_name": "X"}, format="json", **acting).status_code == 403
    assert (
        owner.get("/api/v1/barber/analytics", {"date_from": day_off, "date_to": day_off}, **acting).status_code == 403
    )
    other_shop, _ = new_shop()
    stranger = join(other_shop)
    assert owner.get("/api/v1/barber/services", HTTP_X_SHOP_BARBER=str(stranger.id)).status_code == 404
    assert owner.get("/api/v1/barber/services", HTTP_X_SHOP_BARBER="not-a-uuid").status_code == 404
    assert (
        login(member.owner.telegram_id).get("/api/v1/barber/services", HTTP_X_SHOP_BARBER=str(owner_ws.id)).status_code
        == 404
    )  # мастер не управляет владельцем


# --- Зарплаты (этап 18, D57) ----------------------------------------------------------------


def test_salary_percent_and_fixed_payout_becomes_shop_expense(admin, login) -> None:  # type: ignore[no-untyped-def]
    from apps.finance.salaries import earned

    shop, owner_ws = new_shop()
    percent_barber, fixed_barber = join(shop), join(shop)
    # Точное время, а не «сутки и N часов назад»: после обеда визит уходил бы в позавчера.
    noon = datetime.combine(date.today() - timedelta(days=1), time(12), tzinfo=ZoneInfo("Asia/Tashkent"))
    served(percent_barber, "Акмал", 100000, start=noon)
    served(percent_barber, "Бобур", 50000, start=noon + timedelta(hours=2))
    assert owner_ws.owner is not None
    owner = login(owner_ws.owner.telegram_id)
    yesterday = noon.date().isoformat()
    period = f"date_from={yesterday}&date_to={yesterday}"

    assert owner.put(
        f"/api/v1/barber/shop/barbers/{percent_barber.id}/pay",
        {"pay_type": "percent", "pay_value": "40"},
        format="json",
    ).json() == {"pay_type": "percent", "pay_value": "40.00"}
    bad = owner.put(
        f"/api/v1/barber/shop/barbers/{percent_barber.id}/pay",
        {"pay_type": "percent", "pay_value": "120"},
        format="json",
    )
    assert bad.status_code == 400
    owner.put(
        f"/api/v1/barber/shop/barbers/{fixed_barber.id}/pay",
        {"pay_type": "fixed", "pay_value": "3000000"},
        format="json",
    )
    assert (
        owner.put(
            f"/api/v1/barber/shop/barbers/{owner_ws.id}/pay", {"pay_type": "fixed", "pay_value": "1"}, format="json"
        ).status_code
        == 400
    )  # себе — нельзя

    report = owner.get(f"/api/v1/barber/shop/analytics?{period}").json()
    rows = {row["workspace_id"]: row for row in report["barbers"]}
    assert rows[str(percent_barber.id)]["pay"]["due"] == "60000.00"  # 40% от 150 000
    assert rows[str(owner_ws.id)]["pay"] is None

    # «выплачено»: расход шопа «Зарплата», к выплате — ноль, повторно — нечего
    paid = owner.post(f"/api/v1/barber/shop/barbers/{percent_barber.id}/payout?{period}")
    assert paid.status_code == 201 and paid.json()["category"] == "salary" and paid.json()["amount"] == "60000.00"
    assert paid.json()["occurred_on"] == yesterday
    again = owner.get(f"/api/v1/barber/shop/analytics?{period}").json()
    row = next(r for r in again["barbers"] if r["workspace_id"] == str(percent_barber.id))
    assert row["pay"] == {"type": "percent", "value": "40.00", "earned": "60000.00", "paid": "60000.00", "due": "0.00"}
    assert again["totals"]["shop_expenses"] == "60000.00"
    assert owner.post(f"/api/v1/barber/shop/barbers/{percent_barber.id}/payout?{period}").status_code == 400

    # ставка за месяц: целый месяц — вся сумма, полмесяца — половина
    fixed_barber.refresh_from_db()
    assert earned(fixed_barber, Decimal(0), date(2026, 11, 1), date(2026, 11, 30)) == Decimal(3000000)
    assert earned(fixed_barber, Decimal(0), date(2026, 11, 1), date(2026, 11, 15)) == Decimal(1500000)
    assert earned(fixed_barber, Decimal(0), date(2026, 11, 16), date(2026, 12, 31)) == Decimal(4500000)
