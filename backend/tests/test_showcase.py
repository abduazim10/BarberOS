"""seed_showcase: витрина продукта на демо-барбере — данные создаются честно и никому не пишут."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Sum

from apps.booking.models import Appointment, AppointmentStatus, ClientReply
from apps.clients.models import Client
from apps.core import tenant
from apps.finance.models import Expense, MoneyEntry
from apps.notifications.models import Notification
from apps.reviews.models import Review
from apps.reviews.services import public_rating
from apps.workspaces.models import Workspace

pytestmark = pytest.mark.django_db


def test_showcase_fills_demo_barber_without_messages(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = True  # команды витрины работают только в режиме отладки
    call_command("seed_demo")
    call_command("seed_showcase")
    workspace = Workspace.objects.get(slug="demo_barber")

    with tenant.tenant_context(workspace.id):
        statuses = set(Appointment.objects.values_list("status", flat=True))
        assert {AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW, AppointmentStatus.CANCELLED} <= statuses
        assert AppointmentStatus.CONFIRMED in statuses  # есть и будущие записи
        assert Appointment.objects.filter(client_reply=ClientReply.CANT_COME).exists()
        assert Client.objects.filter(is_blocked=True).count() == 1
        assert Client.objects.exclude(notes="").exists()
        assert MoneyEntry.objects.aggregate(total=Sum("amount"))["total"] > 0
        assert Expense.objects.exists()
        assert Review.objects.exclude(text="").exists()
    assert public_rating(workspace) is not None  # от 5 оценок рейтинг виден клиентам и на сайте
    assert not Notification.objects.exists()  # ни одного сообщения выдуманным людям

    with pytest.raises(CommandError):
        call_command("seed_showcase")  # второй раз без --reset — отказ, а не дубли

    call_command("seed_showcase", "--reset")
    with tenant.tenant_context(workspace.id):
        assert Client.objects.filter(is_blocked=True).count() == 1  # пересоздано, а не удвоено
