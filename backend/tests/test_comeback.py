"""«Пора подстричься?» клиенту, который давно не приходил (D61)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from apps.booking.comeback import send_comeback_reminders
from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.clients.models import Client
from apps.core import tenant
from apps.notifications.models import Notification, NotificationKind
from apps.workspaces.models import Plan, PlanCode, Workspace
from tests.test_booking import TASHKENT, client_user, open_barber

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=TASHKENT)


@pytest.mark.django_db
def test_only_clients_gone_for_weeks_get_one_reminder(make_user, make_workspace, login, settings) -> None:  # type: ignore[no-untyped-def]
    settings.MINI_APP_URL = "https://app.example.com/app/"
    workspace, service = open_barber(make_user, make_workspace)
    assert workspace.owner is not None

    hours = iter(range(24))

    def visit(client: Client, days_ago: int, status: str = AppointmentStatus.COMPLETED) -> None:
        start = NOW - timedelta(days=days_ago, hours=next(hours))  # визиты не пересекаются
        end = start + timedelta(hours=1)
        Appointment.objects.create(
            client=client,
            service=service,
            service_name=service.name,
            price=service.price,
            duration_min=60,
            start_at=start,
            end_at=end,
            blocked_from=start,
            blocked_to=end,
            status=status,
            created_by=Party.CLIENT,
        )

    gone, recent, ancient, booked, blocked, no_show = (client_user() for _ in range(6))
    with tenant.tenant_context(workspace.id):
        cards = {user.pk: Client.objects.create(name="К", telegram_user=user) for user in (gone, recent, ancient)}
        visit(cards[gone.pk], 60)
        visit(cards[gone.pk], 30)
        visit(cards[recent.pk], 30)
        visit(cards[recent.pk], 10)  # уже приходил снова
        visit(cards[ancient.pk], 90)  # старая база: массово не пишем
        waiting = Client.objects.create(name="Записан", telegram_user=booked)
        visit(waiting, 30)
        visit(waiting, -3, AppointmentStatus.CONFIRMED)
        visit(Client.objects.create(name="Блок", telegram_user=blocked, is_blocked=True), 30)
        missed = Client.objects.create(name="Неявка", telegram_user=no_show)
        visit(missed, 30)
        visit(missed, 10, AppointmentStatus.NO_SHOW)
        visit(Client.objects.create(name="Без Telegram"), 30)

    assert send_comeback_reminders(NOW.replace(hour=8)) == 0  # рано утром не пишем
    assert send_comeback_reminders(NOW) == 1
    message = Notification.objects.get(kind=NotificationKind.COMEBACK)
    assert message.recipient == gone and workspace.display_name in message.text
    assert f"mode=client&barber={workspace.slug}" in str(message.buttons)
    assert send_comeback_reminders(NOW + timedelta(days=1)) == 0  # на один визит — одно сообщение

    # барбер выключил
    api = login(workspace.owner.telegram_id)
    assert api.get("/api/v1/barber/booking-settings").json()["comeback_weeks"] == 4
    assert api.patch("/api/v1/barber/booking-settings", {"comeback_weeks": 13}, format="json").status_code == 400
    assert api.patch("/api/v1/barber/booking-settings", {"comeback_weeks": 0}, format="json").status_code == 200
    Notification.objects.all().delete()
    assert send_comeback_reminders(NOW) == 0

    # салону красоты — свой текст (D62)
    api.patch("/api/v1/barber/booking-settings", {"comeback_weeks": 4}, format="json")
    plan, _ = Plan.objects.get_or_create(code=PlanCode.MASTER_1, defaults={"name": "Мастер"})
    Workspace.objects.filter(pk=workspace.pk).update(plan=plan)
    api.patch("/api/v1/barber/profile", {"theme": "nude"}, format="json")
    assert send_comeback_reminders(NOW) == 1
    salon = Notification.objects.get(kind=NotificationKind.COMEBACK)
    assert "подстричься" not in salon.text and "theme=nude" in str(salon.buttons)
