"""Stage 7: предоплата переводом на карту барбера (раздел 3.5, решения D21–D25)."""

from __future__ import annotations

import itertools
import threading
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.booking.payments import expire_holds, prepayment_for
from apps.booking.services import create_appointment, mark_attendance
from apps.bot import payment_actions
from apps.bot.texts import t
from apps.catalog.models import PrepaymentType, Service
from apps.clients.models import Client
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.finance.models import MoneyEntry, MoneyKind
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.notifications.models import Notification, NotificationKind, NotificationStatus
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Plan, PlanCode, Workspace, WorkspaceStatus

TASHKENT = ZoneInfo("Asia/Tashkent")
CARD = "4111111111111111"  # проходит проверку Луна
_ids = itertools.count(9_800_001)


# --- Подготовка ---------------------------------------------------------------------------


def plan_of(code: str) -> Plan:
    """Тариф из миграции. Тесты с потоками очищают базу целиком, поэтому создаём, если нет."""
    plan, _ = Plan.objects.get_or_create(
        code=code, defaults={"name": code, "has_prepayment": code == PlanCode.TARIFF_2}
    )
    return plan


def barber(make_user, make_workspace, *, plan: str = PlanCode.TARIFF_2, card: str = CARD) -> tuple[Workspace, Service]:  # type: ignore[no-untyped-def]
    """Активный барбер с услугой 100 000 сум и предоплатой 30%."""
    workspace = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    Workspace.objects.filter(pk=workspace.pk).update(plan=plan_of(plan), card_number=card, card_holder="AZIZ KARIMOV")
    workspace = Workspace.objects.select_related("owner", "plan").get(pk=workspace.pk)
    with tenant.tenant_context(workspace.id):
        for weekday in range(7):
            WorkPattern.objects.create(weekday=weekday, start_time=time(10), end_time=time(20))
        service = Service.objects.create(
            name="Стрижка", price=100000, duration_min=60, prepayment_type=PrepaymentType.PERCENT, prepayment_value=30
        )
    return workspace, service


@pytest.fixture
def make_barber(make_user, make_workspace):  # type: ignore[no-untyped-def]
    return lambda **options: barber(make_user, make_workspace, **options)


def client() -> TelegramUser:
    return TelegramUser.objects.create(
        telegram_id=next(_ids), first_name="Тимур", phone="+998901112233", phone_verified_at=timezone.now()
    )


def at(days_ahead: int, hour: int) -> datetime:
    day = (timezone.now().astimezone(TASHKENT) + timedelta(days=days_ahead)).date()
    return datetime.combine(day, time(hour), tzinfo=TASHKENT)


def book(
    workspace: Workspace, service: Service, user: TelegramUser | None, start: datetime, by: Party = Party.CLIENT
) -> Appointment:
    with tenant.tenant_context(workspace.id):
        card, _ = (
            Client.objects.get_or_create(telegram_user=user, defaults={"name": "Тимур"})
            if user
            else (
                Client.objects.create(name="Без Telegram"),
                True,
            )
        )
        return create_appointment(
            workspace=workspace, client=card, service=service, start_at=start, by=by, actor_telegram_id=None
        )


def refresh(workspace: Workspace, appointment: Appointment) -> Appointment:
    with tenant.tenant_context(workspace.id):
        return Appointment.objects.select_related("client").get(pk=appointment.pk)


def money(workspace: Workspace, kind: MoneyKind) -> list[MoneyEntry]:
    with tenant.tenant_context(workspace.id):
        return list(MoneyEntry.objects.filter(kind=kind))


def queued(appointment: Appointment, kind: NotificationKind) -> list[Notification]:
    return list(
        Notification.objects.filter(appointment_id=appointment.id, kind=kind, status=NotificationStatus.PENDING)
    )


def profile_of(user: TelegramUser) -> BotUserProfile:
    return BotUserProfile(id=user.telegram_id, first_name=user.first_name)


def send_receipt(user: TelegramUser, appointment: Appointment, ref: str = "photo:AgACAgIAAx0") -> str:
    payment_actions.handle_pay_claim(profile_of(user), str(appointment.id))
    return payment_actions.handle_receipt(profile_of(user), ref)[0].text


# --- Сумма предоплаты -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "value", "price", "expected"),
    [
        (PrepaymentType.PERCENT, 30, 125000, Decimal(37500)),
        (PrepaymentType.PERCENT, 33, 100001, Decimal(33000)),  # до целого сума (D22)
        (PrepaymentType.FIXED, 50000, 120000, Decimal(50000)),
        (PrepaymentType.NONE, None, 120000, None),
    ],
)
def test_prepayment_amount(kind: str, value: int | None, price: int, expected: Decimal | None) -> None:
    service = Service(price=Decimal(price), prepayment_type=kind, prepayment_value=value)
    assert prepayment_for(service) == expected


# --- Запись с предоплатой ------------------------------------------------------------


@pytest.mark.django_db
def test_client_booking_on_tariff_2_waits_for_payment(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    appointment = book(workspace, service, client(), at(3, 11))

    assert appointment.status == AppointmentStatus.AWAITING_PAYMENT
    assert appointment.prepayment_amount == Decimal(30000)
    hold = appointment.hold_expires_at
    assert hold is not None
    assert timezone.now() + timedelta(minutes=19) < hold <= timezone.now() + timedelta(minutes=20)
    details = queued(appointment, NotificationKind.PAYMENT_DETAILS)[0]
    assert "<code>4111 1111 1111 1111</code>" in details.text and "AZIZ KARIMOV" in details.text
    assert details.buttons[0][0]["callback_data"] == f"pay_claim:{appointment.id}"
    # Барбер и напоминания — после подтверждения оплаты.
    assert not queued(appointment, NotificationKind.NEW_APPOINTMENT)
    assert not queued(appointment, NotificationKind.REMINDER_24H)


@pytest.mark.django_db
@pytest.mark.parametrize("setup", [{"plan": PlanCode.TARIFF_1}, {"card": ""}])
def test_no_prepayment_without_tariff_2_or_card(make_barber, setup) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber(**setup)
    assert book(workspace, service, client(), at(3, 11)).status == AppointmentStatus.CONFIRMED


@pytest.mark.django_db
def test_barber_manual_booking_has_no_prepayment(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    appointment = book(workspace, service, client(), at(3, 11), by=Party.BARBER)
    assert appointment.status == AppointmentStatus.CONFIRMED and appointment.prepayment_amount is None


# --- Чек и решение барбера ---------------------------------------------------------


@pytest.mark.django_db
def test_receipt_moves_to_review_and_reaches_barber_with_buttons(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))

    assert send_receipt(user, appointment, "document:BQACAgIAAx") == t("receipt_accepted", "ru")
    appointment = refresh(workspace, appointment)
    assert appointment.status == AppointmentStatus.PAYMENT_REVIEW
    assert appointment.receipt_file_ref == "document:BQACAgIAAx"
    receipt = queued(appointment, NotificationKind.RECEIPT)[0]
    assert receipt.chat_id == workspace.owner.telegram_id
    assert (receipt.media_type, receipt.media_file_id) == ("document", "BQACAgIAAx")
    assert [button["callback_data"] for button in receipt.buttons[0]] == [
        f"pay_ok:{appointment.id}",
        f"pay_no:{appointment.id}",
    ]
    reminder = queued(appointment, NotificationKind.PAYMENT_REVIEW_REMINDER)[0]
    assert appointment.payment_claimed_at is not None
    assert reminder.send_after == appointment.payment_claimed_at + timedelta(hours=1)


@pytest.mark.django_db
def test_receipt_without_button_is_accepted_for_single_booking(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    assert payment_actions.handle_receipt(profile_of(user), "photo:X")[0].text == t("receipt_accepted", "ru")
    assert refresh(workspace, appointment).status == AppointmentStatus.PAYMENT_REVIEW


@pytest.mark.django_db
def test_money_arrived_confirms_once_and_records_income(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    send_receipt(user, appointment)
    barber_profile = profile_of(workspace.owner)

    first = payment_actions.handle_payment_decision(barber_profile, str(appointment.id), True)
    again = payment_actions.handle_payment_decision(barber_profile, str(appointment.id), True)
    assert first[0].text == t("payment_confirmed_by_you", "ru")
    assert again[0].text == t("payment_already_decided", "ru")

    assert refresh(workspace, appointment).status == AppointmentStatus.CONFIRMED
    assert [entry.amount for entry in money(workspace, MoneyKind.PREPAYMENT)] == [Decimal(30000)]
    assert queued(appointment, NotificationKind.CONFIRMED)[0].chat_id == user.telegram_id
    assert queued(appointment, NotificationKind.REMINDER_24H)  # обычные напоминания пошли
    assert not queued(appointment, NotificationKind.PAYMENT_REVIEW_REMINDER)


@pytest.mark.django_db
def test_money_missing_cancels_with_reason_in_client_language(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    TelegramUser.objects.filter(pk=user.pk).update(language="uz")
    user.refresh_from_db()
    appointment = book(workspace, service, user, at(3, 11))
    send_receipt(user, appointment)

    payment_actions.handle_payment_decision(profile_of(workspace.owner), str(appointment.id), False)
    appointment = refresh(workspace, appointment)
    assert appointment.status == AppointmentStatus.CANCELLED
    assert appointment.cancel_reason == t("reason_payment_not_received", "uz")
    assert queued(appointment, NotificationKind.CANCELLED)[0].chat_id == user.telegram_id
    assert money(workspace, MoneyKind.PREPAYMENT) == []


@pytest.mark.django_db
def test_other_barber_and_other_client_cannot_act(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    other_workspace, _ = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))

    stranger = client()
    assert payment_actions.handle_pay_claim(profile_of(stranger), str(appointment.id))[0].text == t(
        "appointment_not_found", "ru"
    )
    send_receipt(user, appointment)
    intruder = profile_of(other_workspace.owner)
    assert payment_actions.handle_payment_decision(intruder, str(appointment.id), True)[0].text == t(
        "appointment_not_found", "ru"
    )
    assert refresh(workspace, appointment).status == AppointmentStatus.PAYMENT_REVIEW


# --- Истечение брони ----------------------------------------------------------------------


@pytest.mark.django_db
def test_unpaid_hold_expires_and_frees_the_slot(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(hold_expires_at=timezone.now() - timedelta(seconds=1))

    assert expire_holds() == 1
    expired = refresh(workspace, appointment)
    assert expired.status == AppointmentStatus.EXPIRED and expired.cancelled_by == Party.SYSTEM
    assert queued(appointment, NotificationKind.HOLD_EXPIRED)[0].chat_id == user.telegram_id
    assert not queued(appointment, NotificationKind.PAYMENT_DETAILS)
    # Время свободно: другой клиент записывается на то же время.
    assert book(workspace, service, client(), at(3, 11)).status == AppointmentStatus.AWAITING_PAYMENT
    # Чек после срока не принимается.
    assert payment_actions.handle_pay_claim(profile_of(user), str(appointment.id))[0].text == t(
        "not_awaiting_payment", "ru"
    )


@pytest.mark.django_db
def test_receipt_just_after_deadline_is_rejected_and_review_does_not_expire(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    late = book(workspace, service, user, at(3, 11))
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=late.pk).update(hold_expires_at=timezone.now() - timedelta(seconds=1))
    assert payment_actions.handle_receipt(profile_of(user), "photo:X")[0].text == t("hold_expired_reply", "ru")

    in_review = book(workspace, service, user, at(4, 11))
    send_receipt(user, in_review)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=in_review.pk).update(hold_expires_at=timezone.now() - timedelta(hours=1))
    expire_holds()
    # Таймер остановлен чеком: запись в «проверке оплаты» не сгорает.
    assert refresh(workspace, in_review).status == AppointmentStatus.PAYMENT_REVIEW


@pytest.mark.django_db(transaction=True)
def test_parallel_money_arrived_presses_create_one_income(make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber(make_user, make_workspace)
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    send_receipt(user, appointment)
    presses = 6
    gate = threading.Barrier(presses)
    answers: list[str] = []

    def press() -> None:
        try:
            gate.wait()
            answers.append(
                payment_actions.handle_payment_decision(profile_of(workspace.owner), str(appointment.id), True)[0].text  # type: ignore[arg-type]
            )
        finally:
            connection.close()

    threads = [threading.Thread(target=press) for _ in range(presses)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert answers.count(t("payment_confirmed_by_you", "ru")) == 1
    assert len(money(workspace, MoneyKind.PREPAYMENT)) == 1


# --- Возврат и оплата визита -------------------------------------------------------


@pytest.mark.django_db
def test_refund_once_for_cancelled_prepaid_booking(make_barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    send_receipt(user, appointment)
    payment_actions.handle_payment_decision(profile_of(workspace.owner), str(appointment.id), True)

    api = login(workspace.owner.telegram_id)
    early = api.post(f"/api/v1/barber/appointments/{appointment.id}/refund")
    assert early.json()["error"]["code"] == "refund_not_allowed"  # запись ещё действует
    api.post(f"/api/v1/barber/appointments/{appointment.id}/cancel", {"reason": "Заболел"}, format="json")

    done = api.post(f"/api/v1/barber/appointments/{appointment.id}/refund")
    assert done.status_code == 200, done.content
    assert done.json()["prepayment_refunded"] is True
    assert (
        api.post(f"/api/v1/barber/appointments/{appointment.id}/refund").json()["error"]["code"] == "already_refunded"
    )
    assert [entry.amount for entry in money(workspace, MoneyKind.REFUND)] == [Decimal(30000)]


@pytest.mark.django_db
def test_visit_payment_is_price_minus_prepayment(make_barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    appointment = book(workspace, service, user, at(3, 11))
    send_receipt(user, appointment)
    payment_actions.handle_payment_decision(profile_of(workspace.owner), str(appointment.id), True)
    begin = timezone.now() - timedelta(hours=2)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(
            start_at=begin, end_at=begin + timedelta(hours=1), blocked_from=begin, blocked_to=begin + timedelta(hours=1)
        )
        mark_attendance(refresh(workspace, appointment), came=True, payment_method="cash", actor_telegram_id=None)
    payments = money(workspace, MoneyKind.PAYMENT)
    assert [(entry.amount, entry.method) for entry in payments] == [(Decimal(70000), "cash")]
    with pytest.raises(DomainError), tenant.tenant_context(workspace.id):
        mark_attendance(refresh(workspace, appointment), came=True, payment_method="cash", actor_telegram_id=None)
    assert len(money(workspace, MoneyKind.PAYMENT)) == 1


# --- Карта барбера ---------------------------------------------------------------------


@pytest.mark.django_db
def test_card_validation_masked_audit_and_notice(make_barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = make_barber(card="")
    api = login(workspace.owner.telegram_id)

    typo = api.patch("/api/v1/barber/profile", {"card_number": "4111 1111 1111 1112"}, format="json")
    assert typo.status_code == 400 and "card_number" in typo.json()["error"]["fields"]

    saved = api.patch(
        "/api/v1/barber/profile",
        {"card_number": "4111 1111 1111 1111", "card_holder": "  AZIZ   KARIMOV "},
        format="json",
    )
    assert saved.status_code == 200, saved.content
    assert saved.json()["card_number"] == CARD and saved.json()["card_holder"] == "AZIZ KARIMOV"
    assert saved.json()["plan"] == {"code": "TARIFF_2", "has_prepayment": True}

    notice = Notification.objects.get(kind=NotificationKind.CARD_CHANGED)
    assert notice.chat_id == workspace.owner.telegram_id and "4111 •••• •••• 1111" in notice.text
    audit_texts = [str(event.details) for event in AuditEvent.objects.filter(workspace_id=workspace.id)]
    assert audit_texts and not any(CARD in text for text in audit_texts)  # полный номер в журнал не попадает


# --- API клиента ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_client_api_shows_amount_card_and_claims_payment(make_barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = make_barber()
    user = client()
    api = login(user.telegram_id)

    card_page = api.get(f"/api/v1/client/barbers/{workspace.slug}").json()
    assert card_page["services"][0]["prepayment_amount"] == "30000"

    created = api.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": at(3, 11).isoformat()},
        format="json",
    ).json()
    assert created["status"] == "awaiting_payment"
    assert created["payment"] == {"card_number": CARD, "card_holder": "AZIZ KARIMOV"}

    claimed = api.post(f"/api/v1/client/appointments/{created['id']}/payment-claim")
    assert claimed.status_code == 200, claimed.content
    user.refresh_from_db()
    assert user.pending_action == f"receipt:{created['id']}"
    assert Notification.objects.filter(kind=NotificationKind.RECEIPT_REQUEST, chat_id=user.telegram_id).exists()
