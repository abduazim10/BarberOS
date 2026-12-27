"""Stage 9: админ-панель — доступ, подписки, подтверждение в боте, задачи воркера, удаление, экспорт."""

from __future__ import annotations

import io
import itertools
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook

from apps.adminpanel.export import build_workbook, send_export
from apps.adminpanel.jobs import run_subscription_jobs
from apps.adminpanel.models import AdminConfirmation, ConfirmAction
from apps.adminpanel.subscriptions import add_months, request_confirmation
from apps.audit.models import AuditEvent
from apps.bot import admin_actions
from apps.bot.texts import t
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.notifications.models import Notification, NotificationKind
from apps.workspaces.models import Plan, PlanCode, Workspace, WorkspaceStatus

pytestmark = pytest.mark.django_db

ADMIN_ID = 7_700_001
TASHKENT = ZoneInfo("Asia/Tashkent")
_ids = itertools.count(7_700_100)


@pytest.fixture
def admin(settings, login):  # type: ignore[no-untyped-def]
    settings.ADMIN_TELEGRAM_IDS = frozenset({ADMIN_ID})
    settings.TELEGRAM_BOT_USERNAME = "barberosuz_bot"
    for code, has_prepayment in ((PlanCode.TARIFF_1, False), (PlanCode.TARIFF_2, True)):
        Plan.objects.get_or_create(code=code, defaults={"name": code, "has_prepayment": has_prepayment})
    return login(ADMIN_ID)


@pytest.fixture
def barber(make_user, make_workspace):  # type: ignore[no-untyped-def]
    return lambda status=None: make_workspace(owner=make_user(telegram_id=next(_ids)), status=status)


def admin_profile() -> BotUserProfile:
    return BotUserProfile(id=ADMIN_ID, first_name="Админ")


def in_days(days: int) -> str:
    return (timezone.now().astimezone(TASHKENT) + timedelta(days=days)).date().isoformat()


def last_confirmation() -> AdminConfirmation:
    return AdminConfirmation.objects.latest("created_at")


# --- Доступ --------------------------------------------------------------------------------


def test_only_admin_session_reaches_admin_api(admin, login, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber()
    assert admin.get("/api/v1/admin/barbers").status_code == 200
    assert login(workspace.owner.telegram_id).get("/api/v1/admin/barbers").status_code == 403
    assert login(next(_ids)).get("/api/v1/admin/plans").status_code == 403


# --- Активация, продление, тариф ----------------------------------------------------


def test_activate_sets_plan_and_end_of_day_and_notifies_barber(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber()
    until = in_days(30)
    response = admin.post(
        f"/api/v1/admin/barbers/{workspace.id}/activate", {"plan": "TARIFF_2", "active_until": until}, format="json"
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["status"] == "active" and body["plan"] == "TARIFF_2"
    workspace.refresh_from_db()
    assert workspace.active_until is not None
    assert workspace.active_until.astimezone(TASHKENT).strftime("%Y-%m-%d %H:%M:%S") == f"{until} 23:59:59"

    notice = Notification.objects.get(kind=NotificationKind.SUBSCRIPTION_ACTIVATED)
    assert notice.chat_id == workspace.owner.telegram_id
    assert f"start=b_{workspace.slug}" in notice.text
    assert AuditEvent.objects.filter(action="admin.activated", actor_telegram_id=ADMIN_ID).exists()

    again = admin.post(
        f"/api/v1/admin/barbers/{workspace.id}/activate", {"plan": "TARIFF_1", "active_until": until}, format="json"
    )
    assert again.json()["error"]["code"] == "already_active"


def test_extend_from_current_date_or_from_today(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber()
    admin.post(
        f"/api/v1/admin/barbers/{workspace.id}/activate",
        {"plan": "TARIFF_1", "active_until": "2027-01-15"},
        format="json",
    )
    extended = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"months": 1}, format="json").json()
    assert extended["active_until"].startswith("2027-02-15")

    # Срок уже прошёл — месяц считается от сегодня.
    Workspace.objects.filter(pk=workspace.pk).update(active_until=timezone.now() - timedelta(days=10))
    today = timezone.now().astimezone(TASHKENT).date()
    after = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"months": 3}, format="json").json()
    assert after["active_until"].startswith(add_months(today, 3).isoformat())

    past = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"until": "2020-01-01"}, format="json")
    assert past.json()["error"]["code"] == "extension_shorter"

    # Срок истёк, а дата в прошлом — всё равно отказ.
    Workspace.objects.filter(pk=workspace.pk).update(active_until=timezone.now() - timedelta(days=400))
    long_ago = (today - timedelta(days=30)).isoformat()
    expired = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"until": long_ago}, format="json")
    assert expired.json()["error"]["code"] == "date_in_past"


def test_extend_to_date_never_shortens_subscription(admin, barber) -> None:  # type: ignore[no-untyped-def]
    """D42: «Продлить до даты» раньше текущей «активен до» — отказ, срок не меняется."""
    workspace = barber()
    admin.post(
        f"/api/v1/admin/barbers/{workspace.id}/activate",
        {"plan": "TARIFF_1", "active_until": in_days(60)},
        format="json",
    )
    shorter = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"until": in_days(30)}, format="json")
    assert shorter.status_code == 400 and shorter.json()["error"]["code"] == "extension_shorter"
    same_day = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"until": in_days(60)}, format="json")
    assert same_day.json()["error"]["code"] == "extension_shorter"
    workspace.refresh_from_db()
    assert workspace.active_until is not None
    assert workspace.active_until.astimezone(TASHKENT).date().isoformat() == in_days(60)

    longer = admin.post(f"/api/v1/admin/barbers/{workspace.id}/extend", {"until": in_days(90)}, format="json")
    assert longer.status_code == 200 and longer.json()["active_until"].startswith(in_days(90))


def test_plan_payment_window_and_service_prepayment(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.ACTIVE)
    with tenant.tenant_context(workspace.id):
        service = Service.objects.create(name="Стрижка", price=100000, duration_min=60)

    assert (
        admin.post(f"/api/v1/admin/barbers/{workspace.id}/plan", {"plan": "TARIFF_2"}, format="json").json()["plan"]
        == "TARIFF_2"
    )
    assert (
        admin.post(f"/api/v1/admin/barbers/{workspace.id}/payment-window", {"minutes": 4}, format="json").status_code
        == 400
    )
    assert (
        admin.post(f"/api/v1/admin/barbers/{workspace.id}/payment-window", {"minutes": 30}, format="json").json()[
            "payment_window_min"
        ]
        == 30
    )

    changed = admin.patch(
        f"/api/v1/admin/barbers/{workspace.id}/services/{service.id}",
        {"prepayment_type": "percent", "prepayment_value": "25", "price": "1"},
        format="json",
    )
    assert changed.status_code == 200, changed.content
    with tenant.tenant_context(workspace.id):
        service.refresh_from_db()
    assert service.prepayment_type == "percent" and service.price == 100000  # цену админ не трогает
    detail = admin.get(f"/api/v1/admin/barbers/{workspace.id}").json()
    assert detail["services"][0]["prepayment_value"] == "25.00"


# --- Остановка с подтверждением в боте ------------------------------------------------


def test_stop_requires_bot_confirmation(admin, barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.ACTIVE)
    barber_api = login(workspace.owner.telegram_id)

    response = admin.post(f"/api/v1/admin/barbers/{workspace.id}/stop")
    assert response.status_code == 202
    workspace.refresh_from_db()
    assert workspace.status == WorkspaceStatus.ACTIVE  # без подтверждения ничего не меняется
    prompt = Notification.objects.get(kind=NotificationKind.ADMIN_CONFIRM)
    confirmation = last_confirmation()
    assert prompt.chat_id == ADMIN_ID
    assert prompt.buttons[0][0]["callback_data"] == f"adm_ok:{confirmation.id}"

    # Чужой человек не может подтвердить.
    stranger = BotUserProfile(id=next(_ids), first_name="Чужой")
    assert admin_actions.handle_admin_confirm(stranger, str(confirmation.id))[0].text == t("admin_confirm_failed", "ru")

    assert admin_actions.handle_admin_confirm(admin_profile(), str(confirmation.id))[0].text == t(
        "admin_stopped_done", "ru"
    )
    workspace.refresh_from_db()
    assert workspace.status == WorkspaceStatus.STOPPED and workspace.stopped_at is not None
    notice = Notification.objects.get(kind=NotificationKind.SUBSCRIPTION_STOPPED)
    assert notice.chat_id == workspace.owner.telegram_id and notice.workspace_id is None  # чтобы воркер его отправил
    assert barber_api.get("/api/v1/barber/profile").json()["error"]["code"] == "subscription_stopped"

    # Повторное нажатие ничего не делает.
    assert admin_actions.handle_admin_confirm(admin_profile(), str(confirmation.id))[0].text == t(
        "admin_confirm_failed", "ru"
    )


@pytest.mark.django_db(transaction=True)
def test_bot_confirmation_works_outside_a_transaction(settings, barber) -> None:  # type: ignore[no-untyped-def]
    """Настоящий бот вызывает обработчик без внешней транзакции (в тестах она есть всегда).
    Раньше подтверждение падало: select_for_update cannot be used outside of a transaction."""
    settings.ADMIN_TELEGRAM_IDS = frozenset({ADMIN_ID})
    workspace = barber(WorkspaceStatus.ACTIVE)
    admin_user = TelegramUser.objects.create(telegram_id=ADMIN_ID, first_name="Админ")
    with transaction.atomic():
        confirmation = request_confirmation(admin_user, workspace, ConfirmAction.STOP)

    assert admin_actions.handle_admin_confirm(admin_profile(), str(confirmation.id))[0].text == t(
        "admin_stopped_done", "ru"
    )
    workspace.refresh_from_db()
    assert workspace.status == WorkspaceStatus.STOPPED


def test_expired_or_cancelled_confirmation_does_nothing(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.ACTIVE)
    admin.post(f"/api/v1/admin/barbers/{workspace.id}/stop")
    expired = last_confirmation()
    AdminConfirmation.objects.filter(pk=expired.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert admin_actions.handle_admin_confirm(admin_profile(), str(expired.id))[0].text == t(
        "admin_confirm_failed", "ru"
    )

    admin.post(f"/api/v1/admin/barbers/{workspace.id}/stop")
    # Не latest("created_at"): оба подтверждения могут получить одно и то же время.
    cancelled = AdminConfirmation.objects.exclude(pk=expired.pk).get()
    assert admin_actions.handle_admin_cancel(admin_profile(), str(cancelled.id))[0].text == t(
        "admin_action_cancelled", "ru"
    )
    assert admin_actions.handle_admin_confirm(admin_profile(), str(cancelled.id))[0].text == t(
        "admin_confirm_failed", "ru"
    )
    workspace.refresh_from_db()
    assert workspace.status == WorkspaceStatus.ACTIVE


def test_resume_stopped_barber(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.STOPPED)
    resumed = admin.post(f"/api/v1/admin/barbers/{workspace.id}/resume", {"active_until": in_days(10)}, format="json")
    assert resumed.json()["status"] == "active" and resumed.json()["stopped_at"] is None


# --- Задачи воркера ---------------------------------------------------------------------


def test_subscription_jobs(admin, barber) -> None:  # type: ignore[no-untyped-def]
    now = datetime(2026, 12, 10, 9, 30, tzinfo=TASHKENT)
    ending_soon = barber(WorkspaceStatus.ACTIVE)
    ending_tomorrow = barber(WorkspaceStatus.ACTIVE)
    overdue = barber(WorkspaceStatus.ACTIVE)
    long_stopped = barber(WorkspaceStatus.STOPPED)
    Workspace.objects.filter(pk=ending_soon.pk).update(active_until=now + timedelta(days=2, hours=5))
    Workspace.objects.filter(pk=ending_tomorrow.pk).update(active_until=now + timedelta(hours=20))
    Workspace.objects.filter(pk=overdue.pk).update(active_until=now - timedelta(days=2))
    Workspace.objects.filter(pk=long_stopped.pk).update(stopped_at=now - timedelta(days=15))

    result = run_subscription_jobs(now)
    assert result == {"queued_for_deletion": 1, "reminders": 2, "summaries": 1, "shop_summaries": 0, "comeback": 0}
    long_stopped.refresh_from_db()
    assert long_stopped.status == WorkspaceStatus.PENDING_DELETION
    overdue.refresh_from_db()
    assert overdue.status == WorkspaceStatus.ACTIVE  # остановка только вручную (D29)

    reminders = {n.chat_id: n.text for n in Notification.objects.filter(kind=NotificationKind.SUBSCRIPTION_ENDING)}
    assert (
        "3 дня" in reminders[ending_soon.owner.telegram_id] and "завтра" in reminders[ending_tomorrow.owner.telegram_id]
    )
    summary = Notification.objects.get(kind=NotificationKind.ADMIN_SUMMARY).text
    assert all(f"@{w.slug}" in summary for w in (ending_soon, ending_tomorrow, overdue, long_stopped))

    # Повторный проход в тот же день ничего не дублирует.
    assert run_subscription_jobs(now + timedelta(minutes=10)) == {
        "queued_for_deletion": 0,
        "reminders": 0,
        "summaries": 0,
        "shop_summaries": 0,
        "comeback": 0,
    }


def test_no_summary_before_nine(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.ACTIVE)
    early = datetime(2026, 12, 10, 8, 0, tzinfo=TASHKENT)
    Workspace.objects.filter(pk=workspace.pk).update(active_until=early + timedelta(days=1))
    assert run_subscription_jobs(early)["summaries"] == 0


# --- Удаление -----------------------------------------------------------------------------


def test_delete_removes_only_this_barber_and_keeps_people_and_journal(admin, barber) -> None:  # type: ignore[no-untyped-def]
    doomed = barber(WorkspaceStatus.PENDING_DELETION)
    survivor = barber(WorkspaceStatus.ACTIVE)
    person = TelegramUser.objects.create(telegram_id=next(_ids), first_name="Клиент двух барберов")
    for workspace in (doomed, survivor):
        with tenant.tenant_context(workspace.id):
            Client.objects.create(telegram_user=person, name="Тимур")
            Service.objects.create(name="Стрижка", price=100000, duration_min=60)

    assert admin.post(f"/api/v1/admin/barbers/{survivor.id}/delete").json()["error"]["code"] == "not_in_deletion_queue"
    assert admin.post(f"/api/v1/admin/barbers/{doomed.id}/delete").status_code == 202
    assert admin_actions.handle_admin_confirm(admin_profile(), str(last_confirmation().id))[0].text == t(
        "admin_deleted_done", "ru"
    )

    assert not Workspace.objects.filter(pk=doomed.pk).exists()
    assert TelegramUser.objects.filter(pk=person.pk).exists()  # профиль человека остаётся
    assert TelegramUser.objects.filter(pk=doomed.owner_id).exists()
    with tenant.tenant_context(survivor.id):
        assert Client.objects.count() == 1 and Service.objects.count() == 1
    with tenant.tenant_context(doomed.id):
        assert Client.objects.count() == 0 and Service.objects.count() == 0
    deleted = AuditEvent.objects.get(action="admin.deleted")
    assert deleted.workspace_id == doomed.id and deleted.details["deleted"]["clients"] == 1
    assert AuditEvent.objects.filter(workspace_id=doomed.id).count() > 1  # журнал сохранён (D33)


# --- Экспорт, приглашения, тарифы, журнал ---------------------------------------------


def test_export_builds_three_sheets_and_sends_to_admin(admin, barber) -> None:  # type: ignore[no-untyped-def]
    workspace = barber(WorkspaceStatus.ACTIVE)
    with tenant.tenant_context(workspace.id):
        Client.objects.create(name="Акмал", phone="+998901112233")
    book = load_workbook(io.BytesIO(build_workbook(workspace)))
    assert book.sheetnames == ["Клиенты", "Записи", "Финансы"]
    assert [cell.value for cell in book["Клиенты"][2]][:2] == ["Акмал", "+998901112233"]

    sent: list[dict[str, Any]] = []

    def fake_transport(method: str, payload: dict[str, Any]) -> dict[str, Any]:
        sent.append({"method": method, **payload})
        return {"ok": True}

    send_export(TelegramUser.objects.get(telegram_id=ADMIN_ID), workspace, transport=fake_transport)
    assert sent[0]["method"] == "sendDocument" and sent[0]["chat_id"] == ADMIN_ID
    assert sent[0]["filename"].startswith(f"salonos_{workspace.slug}_") and sent[0]["size"] > 0
    assert AuditEvent.objects.filter(action="admin.exported").exists()


def test_invites_plans_and_journal(admin) -> None:  # type: ignore[no-untyped-def]
    created = admin.post("/api/v1/admin/invites")
    assert created.status_code == 201 and created.json()["url"].startswith("https://t.me/barberosuz_bot?start=inv_")
    assert admin.get("/api/v1/admin/invites").json()[0]["status"] == "active"

    plans = admin.get("/api/v1/admin/plans").json()
    assert plans and not any(plan["has_prepayment"] for plan in plans)  # предоплату пока не продаём (D74)
    price = admin.patch("/api/v1/admin/plans/TARIFF_2", {"price": "150000", "has_prepayment": False}, format="json")
    assert price.json()["price"] == "150000.00" and price.json()["has_prepayment"] is True  # тип тарифа не меняется

    journal = admin.get("/api/v1/admin/audit").json()["results"]
    assert journal[0]["action"] == "admin.plan_price_changed"


def test_add_months_handles_month_ends() -> None:
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2027, 11, 15), 3) == date(2028, 2, 15)
