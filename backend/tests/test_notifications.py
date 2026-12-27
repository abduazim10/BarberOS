"""Stage 6: очередь уведомлений, напоминания, воркер и кнопки барбера в боте."""

from __future__ import annotations

import itertools
import threading
import time as time_module
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.utils import timezone

from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.booking.services import create_appointment
from apps.bot import barber_actions, flows
from apps.bot.texts import t
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.notifications import sender
from apps.notifications.models import Notification, NotificationKind, NotificationStatus
from apps.notifications.queue import enqueue
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Workspace, WorkspaceStatus

TASHKENT = ZoneInfo("Asia/Tashkent")
CTX = flows.BotContext(bot_username="barberosuz_bot")
_ids = itertools.count(9_700_001)


# --- Подготовка ---------------------------------------------------------------------------


def open_barber(make_user, make_workspace) -> tuple[Workspace, Service]:  # type: ignore[no-untyped-def]
    """Активный барбер: каждый день 10:00–20:00, услуга на 60 минут."""
    workspace = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    with tenant.tenant_context(workspace.id):
        for weekday in range(7):
            WorkPattern.objects.create(weekday=weekday, start_time=time(10), end_time=time(20))
        service = Service.objects.create(name="Стрижка", price=120000, duration_min=60)
    return workspace, service


@pytest.fixture
def barber(make_user, make_workspace):  # type: ignore[no-untyped-def]
    return lambda: open_barber(make_user, make_workspace)


def client_user() -> TelegramUser:
    return TelegramUser.objects.create(
        telegram_id=next(_ids), first_name="Тимур", phone="+998901112233", phone_verified_at=timezone.now()
    )


def at(days_ahead: int, hour: int) -> datetime:
    day = (timezone.now().astimezone(TASHKENT) + timedelta(days=days_ahead)).date()
    return datetime.combine(day, time(hour), tzinfo=TASHKENT)


def book(workspace: Workspace, service: Service, client: Client, start: datetime, by: Party) -> Appointment:
    with tenant.tenant_context(workspace.id):
        return create_appointment(
            workspace=workspace, client=client, service=service, start_at=start, by=by, actor_telegram_id=None
        )


def card(workspace: Workspace, user: TelegramUser | None, name: str = "Тимур") -> Client:
    with tenant.tenant_context(workspace.id):
        return Client.objects.create(telegram_user=user, name=name, phone="+998901112233")


def queued(appointment: Appointment, status: str = NotificationStatus.PENDING) -> dict[str, Notification]:
    return {item.kind: item for item in Notification.objects.filter(appointment_id=appointment.id, status=status)}


def move_to_past(workspace: Workspace, appointment: Appointment) -> None:
    """Сдвинуть запись в прошлое, будто визит уже прошёл (для «Клиент пришёл?»)."""
    start = timezone.now() - timedelta(hours=2)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment.pk).update(
            start_at=start, end_at=start + timedelta(hours=1), blocked_from=start, blocked_to=start + timedelta(hours=1)
        )


class FakeTelegram:
    """Заглушка Bot API: отвечает по очереди заданными ответами и запоминает запросы."""

    def __init__(self, *responses: dict[str, Any] | Exception) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def __call__(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(payload)
        response = self.responses.pop(0) if self.responses else {"ok": True}
        if isinstance(response, Exception):
            raise response
        return response


def run_sender(fake: FakeTelegram) -> sender.BatchResult:
    return sender.send_due(transport=fake, pause=0)


# --- Что ставится в очередь ---------------------------------------------------------


@pytest.mark.django_db
def test_client_booking_queues_everything(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user, "<b>Тимур</b>"), at(3, 11), Party.CLIENT)

    items = queued(appointment)
    assert set(items) == {
        NotificationKind.NEW_APPOINTMENT,
        NotificationKind.CONFIRMED,
        NotificationKind.REMINDER_24H,
        NotificationKind.REMINDER_2H,
        NotificationKind.ATTENDANCE,
        NotificationKind.ATTENDANCE_REPEAT,
    }
    new = items[NotificationKind.NEW_APPOINTMENT]
    assert new.chat_id == workspace.owner.telegram_id
    assert new.buttons[0][0]["callback_data"] == f"apt_cancel:{appointment.id}"
    assert "&lt;b&gt;Тимур&lt;/b&gt;" in new.text  # имя клиента экранировано
    assert items[NotificationKind.CONFIRMED].chat_id == user.telegram_id
    assert items[NotificationKind.REMINDER_24H].send_after == appointment.start_at - timedelta(hours=24)
    assert items[NotificationKind.REMINDER_2H].send_after == appointment.start_at - timedelta(hours=2)
    assert items[NotificationKind.ATTENDANCE].send_after == appointment.end_at
    assert items[NotificationKind.ATTENDANCE_REPEAT].send_after == appointment.end_at + timedelta(hours=12)


@pytest.mark.django_db
def test_late_booking_skips_past_reminder_and_barber_booking_has_no_new_notice(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    soon = (timezone.now() + timedelta(hours=5)).astimezone(TASHKENT)
    soon = soon.replace(minute=(soon.minute // 5) * 5, second=0, microsecond=0) + timedelta(minutes=5)
    appointment = book(workspace, service, card(workspace, client_user()), soon, Party.BARBER)

    items = queued(appointment)
    assert NotificationKind.REMINDER_24H not in items  # момент уже прошёл (раздел 3.7)
    assert NotificationKind.REMINDER_2H in items
    assert NotificationKind.NEW_APPOINTMENT not in items  # барбер записал сам
    assert NotificationKind.CONFIRMED in items


@pytest.mark.django_db
def test_client_without_telegram_gets_nothing(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, None), at(3, 11), Party.BARBER)
    assert set(queued(appointment)) == {NotificationKind.ATTENDANCE, NotificationKind.ATTENDANCE_REPEAT}


@pytest.mark.django_db
def test_reschedule_recreates_reminders_and_notifies_other_side(barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    old_reminder = queued(appointment)[NotificationKind.REMINDER_24H]

    api = login(user.telegram_id)
    response = api.post(
        f"/api/v1/client/appointments/{appointment.id}/reschedule",
        {"start_at": at(4, 15).isoformat()},
        format="json",
    )
    assert response.status_code == 200, response.content

    old_reminder.refresh_from_db()
    assert old_reminder.status == NotificationStatus.CANCELLED
    items = queued(appointment)
    assert items[NotificationKind.REMINDER_24H].send_after == at(4, 15) - timedelta(hours=24)
    moved = items[NotificationKind.RESCHEDULED]
    assert moved.chat_id == workspace.owner.telegram_id  # перенёс клиент → сообщение барберу
    assert "Было:" in moved.text and "Стало:" in moved.text


@pytest.mark.django_db
def test_barber_cancel_notifies_client_with_reason_and_drops_reminders(barber, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)

    api = login(workspace.owner.telegram_id)
    api.post(f"/api/v1/barber/appointments/{appointment.id}/cancel", {"reason": "Заболел <i>"}, format="json")

    pending = queued(appointment)
    # Клиенту — сообщение об отмене; карточку записи открепляем (D39).
    assert set(pending) == {NotificationKind.CANCELLED, NotificationKind.CARD_UNPIN}
    assert pending[NotificationKind.CANCELLED].chat_id == user.telegram_id
    assert "Причина: Заболел &lt;i&gt;" in pending[NotificationKind.CANCELLED].text
    assert queued(appointment, NotificationStatus.CANCELLED)[NotificationKind.REMINDER_2H]


# --- Воркер: ответы Telegram ---------------------------------------------------------


def _one_message(text: str = "Привет") -> Notification:
    notification = enqueue(client_user(), NotificationKind.CONFIRMED, text)
    assert notification is not None
    return notification


@pytest.mark.django_db
def test_successful_send() -> None:
    notification = _one_message("<b>Привет</b>")
    fake = FakeTelegram({"ok": True})
    assert run_sender(fake).sent == 1
    notification.refresh_from_db()
    assert notification.status == NotificationStatus.SENT and notification.sent_at is not None
    assert fake.calls[0]["parse_mode"] == "HTML" and fake.calls[0]["chat_id"] == notification.chat_id


@pytest.mark.django_db
def test_429_waits_retry_after_without_losing_message() -> None:
    notification = _one_message()
    run_sender(FakeTelegram({"ok": False, "error_code": 429, "parameters": {"retry_after": 30}}))
    notification.refresh_from_db()
    assert notification.status == NotificationStatus.PENDING
    assert notification.attempts == 0  # лимит Telegram — не наша ошибка, попытку не расходуем
    assert notification.send_after > timezone.now() + timedelta(seconds=25)
    assert run_sender(FakeTelegram()).handled == 0  # раньше срока не отправляется


@pytest.mark.django_db
def test_403_marks_user_blocked_and_stops_messages() -> None:
    first = _one_message()
    user = first.recipient
    later = enqueue(user, NotificationKind.REMINDER_2H, "Позже", send_after=timezone.now() + timedelta(hours=3))
    assert later is not None

    run_sender(FakeTelegram({"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}))
    first.refresh_from_db()
    later.refresh_from_db()
    user.refresh_from_db()
    assert first.status == NotificationStatus.FAILED
    assert later.status == NotificationStatus.CANCELLED
    assert user.bot_blocked_at is not None
    assert enqueue(user, NotificationKind.CONFIRMED, "Ещё") is None  # больше не пишем

    # Пользователь вернулся в бот (/start) — уведомления снова отправляются.
    flows.handle_start(BotUserProfile(id=user.telegram_id), "", CTX)
    user.refresh_from_db()
    assert user.bot_blocked_at is None


@pytest.mark.django_db
def test_400_fails_at_once_and_network_errors_retry_then_fail() -> None:
    bad = _one_message()
    run_sender(FakeTelegram({"ok": False, "error_code": 400, "description": "Bad Request"}))
    bad.refresh_from_db()
    assert bad.status == NotificationStatus.FAILED

    flaky = _one_message()
    for attempt in range(1, sender.MAX_ATTEMPTS + 1):
        Notification.objects.filter(pk=flaky.pk).update(send_after=timezone.now())  # не ждём паузу
        run_sender(FakeTelegram(OSError("timeout")))
        flaky.refresh_from_db()
        assert flaky.attempts == attempt
    assert flaky.status == NotificationStatus.FAILED


@pytest.mark.django_db
def test_stopped_barber_messages_are_not_sent(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    Workspace.objects.filter(pk=workspace.pk).update(status=WorkspaceStatus.STOPPED)
    fake = FakeTelegram()
    result = run_sender(fake)
    assert fake.calls == [] and result.cancelled == 2  # «новая запись» и «подтверждена»
    assert NotificationKind.CONFIRMED in queued(appointment, NotificationStatus.CANCELLED)


@pytest.mark.django_db
def test_reminders_late_after_downtime_are_dropped_but_question_to_barber_stays(barber) -> None:  # type: ignore[no-untyped-def]
    """Воркер стоял несколько дней: «визит через 2 часа» о прошедшем визите не отправляем (D68)."""
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    run_sender(FakeTelegram())  # «новая запись» и «подтверждена» ушли вовремя
    move_to_past(workspace, appointment)
    Notification.objects.filter(status=NotificationStatus.PENDING).update(send_after=timezone.now())

    run_sender(FakeTelegram())
    assert set(queued(appointment, NotificationStatus.CANCELLED)) == {
        NotificationKind.REMINDER_24H,
        NotificationKind.REMINDER_2H,
    }
    assert NotificationKind.ATTENDANCE in queued(appointment, NotificationStatus.SENT)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("day", "hour", "sent"), [(2, 20, NotificationKind.REMINDER_24H), (3, 10, NotificationKind.REMINDER_2H)]
)
def test_late_reminder_is_sent_while_its_text_is_still_true(barber, day, hour, sent, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Визит ещё впереди: в день визита «Завтра ждём вас» уже снимаем, «Скоро визит» отправляем."""
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    run_sender(FakeTelegram())
    Notification.objects.filter(status=NotificationStatus.PENDING).exclude(
        kind__in=(NotificationKind.REMINDER_24H, NotificationKind.REMINDER_2H)
    ).delete()
    now = at(day, hour)
    monkeypatch.setattr(sender.timezone, "now", lambda: now)

    run_sender(FakeTelegram())
    reminders = {NotificationKind.REMINDER_24H, NotificationKind.REMINDER_2H}
    assert reminders & set(queued(appointment, NotificationStatus.SENT)) == {sent}


@pytest.mark.django_db(transaction=True)
def test_two_workers_never_send_the_same_message() -> None:
    messages = [_one_message(f"Сообщение {n}") for n in range(30)]
    sent_chat_texts: list[str] = []
    lock = threading.Lock()

    class SlowTelegram:
        def __call__(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
            time_module.sleep(0.01)  # пока один воркер отправляет, второй пытается взять те же строки
            with lock:
                sent_chat_texts.append(payload["text"])
            return {"ok": True}

    def worker() -> None:
        try:
            while sender.send_due(transport=SlowTelegram(), pause=0).handled:
                pass
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(sent_chat_texts) == sorted(item.text for item in messages)  # каждое — ровно один раз
    assert Notification.objects.filter(status=NotificationStatus.SENT).count() == len(messages)


# --- Кнопки барбера в боте ----------------------------------------------------------


def barber_profile(workspace: Workspace) -> BotUserProfile:
    return BotUserProfile(id=workspace.owner.telegram_id, first_name="Азиз")  # type: ignore[union-attr]


@pytest.mark.django_db
def test_attendance_yes_then_payment_completes_visit(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    move_to_past(workspace, appointment)
    profile = barber_profile(workspace)

    ask = barber_actions.handle_attendance(profile, str(appointment.id), came=True)
    assert ask[0].text == t("ask_payment", "ru")
    assert ask[0].buttons[0][0].value == f"pay_cash:{appointment.id}"

    done = barber_actions.handle_payment(profile, str(appointment.id), "cash")
    assert done[0].text == t("marked_completed_cash", "ru")
    with tenant.tenant_context(workspace.id):
        appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.COMPLETED and appointment.payment_method == "cash"
    assert NotificationKind.ATTENDANCE_REPEAT not in queued(appointment)  # повтор больше не нужен

    again = barber_actions.handle_attendance(profile, str(appointment.id), came=False)
    assert again[0].text == t("already_marked", "ru")


@pytest.mark.django_db
def test_attendance_no_marks_no_show_and_cannot_be_early(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    future = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    profile = barber_profile(workspace)
    assert barber_actions.handle_attendance(profile, str(future.id), came=False)[0].text == t("mark_too_early", "ru")

    move_to_past(workspace, future)
    assert barber_actions.handle_attendance(profile, str(future.id), came=False)[0].text == t("marked_no_show", "ru")
    with tenant.tenant_context(workspace.id):
        future.refresh_from_db()
    assert future.status == AppointmentStatus.NO_SHOW


@pytest.mark.django_db
def test_other_barber_cannot_press_buttons_of_foreign_appointment(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    other_workspace, _ = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    move_to_past(workspace, appointment)
    intruder = barber_profile(other_workspace)

    not_found = t("appointment_not_found", "ru")
    assert barber_actions.handle_attendance(intruder, str(appointment.id), came=False)[0].text == not_found
    assert barber_actions.handle_cancel_request(intruder, str(appointment.id))[0].text == not_found
    assert barber_actions.handle_payment(intruder, "not-a-uuid", "cash")[0].text == not_found


@pytest.mark.django_db
def test_cancel_from_bot_asks_reason_then_cancels(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    user = client_user()
    appointment = book(workspace, service, card(workspace, user), at(3, 11), Party.CLIENT)
    profile = barber_profile(workspace)

    assert barber_actions.handle_text(profile, "Привет")[0].text == t("use_buttons", "ru")
    ask = barber_actions.handle_cancel_request(profile, str(appointment.id))
    assert ask[0].text == t("ask_cancel_reason", "ru")

    done = barber_actions.handle_text(profile, "  Заболел, извините  ")
    assert done[0].text.startswith(t("appointment_cancelled_by_you", "ru"))
    with tenant.tenant_context(workspace.id):
        appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.CANCELLED
    assert appointment.cancel_reason == "Заболел, извините"
    assert queued(appointment)[NotificationKind.CANCELLED].chat_id == user.telegram_id

    # Следующий текст — уже не причина отмены.
    assert barber_actions.handle_text(profile, "ещё текст")[0].text == t("use_buttons", "ru")


@pytest.mark.django_db
def test_keep_button_aborts_cancellation(barber) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber()
    appointment = book(workspace, service, card(workspace, client_user()), at(3, 11), Party.CLIENT)
    profile = barber_profile(workspace)
    barber_actions.handle_cancel_request(profile, str(appointment.id))
    assert barber_actions.handle_keep(profile)[0].text == t("appointment_kept", "ru")
    barber_actions.handle_text(profile, "Заболел")
    with tenant.tenant_context(workspace.id):
        appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.CONFIRMED
