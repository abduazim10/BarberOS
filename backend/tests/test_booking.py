"""Stage 4: записи — создание, двойная запись, правила 12/24 часа, изоляция, конфликты графика."""

from __future__ import annotations

import itertools
import threading
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.booking.services import create_appointment
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Workspace, WorkspaceStatus

TASHKENT = ZoneInfo("Asia/Tashkent")
_ids = itertools.count(9_000_001)


def local_day(days_ahead: int):  # type: ignore[no-untyped-def]
    return (timezone.now().astimezone(TASHKENT) + timedelta(days=days_ahead)).date()


def at(day, hour: int, minute: int = 0) -> datetime:  # type: ignore[no-untyped-def]
    return datetime.combine(day, time(hour, minute), tzinfo=TASHKENT)


def iso(moment: datetime) -> str:
    return moment.isoformat()


def open_barber(make_user, make_workspace) -> tuple[Workspace, Service]:  # type: ignore[no-untyped-def]
    """Активный барбер: работает каждый день 10:00–20:00, услуга на 60 минут."""
    owner = make_user(telegram_id=next(_ids))
    workspace = make_workspace(owner=owner, status=WorkspaceStatus.ACTIVE)
    with tenant.tenant_context(workspace.id):
        for weekday in range(7):
            WorkPattern.objects.create(weekday=weekday, start_time=time(10), end_time=time(20))
        service = Service.objects.create(name="Стрижка", price=120000, duration_min=60)
    return workspace, service


def client_user(telegram_id: int | None = None) -> TelegramUser:
    return TelegramUser.objects.create(
        telegram_id=telegram_id or next(_ids),
        first_name="Тимур",
        phone="+998901112233",
        phone_verified_at=timezone.now(),
    )


@pytest.fixture
def barber_setup(make_user, make_workspace):  # type: ignore[no-untyped-def]
    return lambda: open_barber(make_user, make_workspace)


def book(client_api, workspace, service, start, key=None):  # type: ignore[no-untyped-def]
    headers = {"HTTP_IDEMPOTENCY_KEY": key} if key else {}
    return client_api.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": iso(start)},
        format="json",
        **headers,
    )


# --- Клиент записывается ------------------------------------------------------------


@pytest.mark.django_db
def test_client_sees_slots_and_books(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    user = client_user()
    api = login(user.telegram_id)
    day = local_day(3)

    slots = api.get(
        f"/api/v1/client/barbers/{workspace.slug}/availability",
        {"service_id": str(service.id), "date_from": day.isoformat(), "date_to": day.isoformat()},
    ).json()
    assert slots["days"][0]["starts"][0] == iso(at(day, 10))

    response = book(api, workspace, service, at(day, 11))
    assert response.status_code == 201, response.content
    assert response.json()["status"] == "confirmed"
    assert response.json()["service_name"] == "Стрижка"

    again = api.get(
        f"/api/v1/client/barbers/{workspace.slug}/availability",
        {"service_id": str(service.id), "date_from": day.isoformat(), "date_to": day.isoformat()},
    ).json()
    assert iso(at(day, 11)) not in again["days"][0]["starts"]


@pytest.mark.django_db
def test_taken_slot_and_off_grid_time_are_rejected(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    first, second = login(client_user().telegram_id), login(client_user().telegram_id)
    day = local_day(3)
    assert book(first, workspace, service, at(day, 11)).status_code == 201

    taken = book(second, workspace, service, at(day, 11, 30))  # пересекается с 11:00–12:00
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "slot_unavailable"
    assert book(second, workspace, service, at(day, 12, 7)).status_code == 409  # не по сетке


@pytest.mark.django_db
def test_naive_time_without_timezone_is_rejected(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    api = login(client_user().telegram_id)
    day = local_day(3)
    response = api.post(
        f"/api/v1/client/barbers/{workspace.slug}/appointments",
        {"service_id": str(service.id), "start_at": f"{day.isoformat()}T11:00:00"},
        format="json",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_idempotency_key_returns_same_answer(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    api = login(client_user().telegram_id)
    day = local_day(3)
    first = book(api, workspace, service, at(day, 11), key="booking-key-0001")
    repeat = book(api, workspace, service, at(day, 11), key="booking-key-0001")
    assert first.status_code == repeat.status_code == 201
    assert first.json()["id"] == repeat.json()["id"]
    with tenant.tenant_context(workspace.id):
        assert Appointment.objects.count() == 1

    other_body = book(api, workspace, service, at(day, 15), key="booking-key-0001")
    assert other_body.status_code == 422


@pytest.mark.django_db
def test_client_without_phone_cannot_book(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    response = book(login(next(_ids)), workspace, service, at(local_day(3), 11))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "phone_required"


@pytest.mark.django_db
def test_blocked_client_and_inactive_barber(barber_setup, login, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    user = client_user()
    api = login(user.telegram_id)
    with tenant.tenant_context(workspace.id):
        Client.objects.create(telegram_user=user, name="Тимур", is_blocked=True)
    assert book(api, workspace, service, at(local_day(3), 11)).json()["error"]["code"] == "client_blocked"

    pending = make_workspace()  # ещё не активирован — для клиента его нет
    assert api.get(f"/api/v1/client/barbers/{pending.slug}").status_code == 404


# --- Правила 12 и 24 часов -----------------------------------------------------------


def _barber_books_soon(workspace, service, client_tg_user, hours_ahead: int) -> Appointment:  # type: ignore[no-untyped-def]
    """Запись через несколько часов (так может записать только барбер)."""
    start = timezone.now().astimezone(TASHKENT) + timedelta(hours=hours_ahead)
    start = start.replace(minute=(start.minute // 5) * 5, second=0, microsecond=0) + timedelta(minutes=5)
    with tenant.tenant_context(workspace.id):
        client = Client.objects.create(telegram_user=client_tg_user, name="Тимур")
        return create_appointment(
            workspace=workspace, client=client, service=service, start_at=start, by=Party.BARBER, actor_telegram_id=None
        )


@pytest.mark.django_db
def test_client_deadlines(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    user = client_user()
    api = login(user.telegram_id)
    soon = _barber_books_soon(workspace, service, user, hours_ahead=6)

    cancel = api.post(f"/api/v1/client/appointments/{soon.id}/cancel", {}, format="json")
    assert cancel.json()["error"]["code"] == "cancel_too_late"
    move = api.post(
        f"/api/v1/client/appointments/{soon.id}/reschedule", {"start_at": iso(at(local_day(5), 11))}, format="json"
    )
    assert move.json()["error"]["code"] == "reschedule_too_late"


@pytest.mark.django_db
def test_client_reschedules_and_cancels_in_time(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    api = login(client_user().telegram_id)
    appointment_id = book(api, workspace, service, at(local_day(3), 11)).json()["id"]

    moved = api.post(
        f"/api/v1/client/appointments/{appointment_id}/reschedule",
        {"start_at": iso(at(local_day(4), 15))},
        format="json",
    )
    assert moved.status_code == 200, moved.content
    assert moved.json()["start_at"].startswith(local_day(4).isoformat())

    cancelled = api.post(f"/api/v1/client/appointments/{appointment_id}/cancel", {}, format="json")
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_by"] == "client"
    # Время снова свободно.
    assert book(api, workspace, service, at(local_day(4), 15)).status_code == 201


# --- Барбер ------------------------------------------------------------------------


@pytest.mark.django_db
def test_barber_manual_booking_cancel_requires_reason(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    barber_api = login(workspace.owner.telegram_id)
    client_id = barber_api.post("/api/v1/barber/clients", {"name": "Акмал"}, format="json").json()["id"]

    late_evening = at(local_day(2), 21)  # вне рабочих часов — барберу можно
    created = barber_api.post(
        "/api/v1/barber/appointments",
        {"client_id": client_id, "service_id": str(service.id), "start_at": iso(late_evening)},
        format="json",
    )
    assert created.status_code == 201, created.content
    appointment_id = created.json()["id"]

    no_reason = barber_api.post(f"/api/v1/barber/appointments/{appointment_id}/cancel", {}, format="json")
    assert no_reason.json()["error"]["code"] == "reason_required"
    done = barber_api.post(
        f"/api/v1/barber/appointments/{appointment_id}/cancel", {"reason": "Заболел, извините"}, format="json"
    )
    assert done.json()["cancel_reason"] == "Заболел, извините"

    day = local_day(2).isoformat()
    calendar = barber_api.get("/api/v1/barber/appointments", {"date_from": day, "date_to": day}).json()
    assert [item["id"] for item in calendar] == [appointment_id]


@pytest.mark.django_db
def test_barbers_and_clients_cannot_touch_foreign_appointments(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    other_workspace, _ = barber_setup()
    owner_client = login(client_user().telegram_id)
    appointment_id = book(owner_client, workspace, service, at(local_day(3), 11)).json()["id"]

    other_barber = login(other_workspace.owner.telegram_id)
    stranger = login(client_user().telegram_id)
    assert (
        other_barber.post(
            f"/api/v1/barber/appointments/{appointment_id}/cancel", {"reason": "x"}, format="json"
        ).status_code
        == 404
    )
    assert stranger.post(f"/api/v1/client/appointments/{appointment_id}/cancel", {}, format="json").status_code == 404
    assert stranger.get("/api/v1/client/appointments").json() == []
    assert [item["id"] for item in owner_client.get("/api/v1/client/appointments").json()] == [appointment_id]


@pytest.mark.django_db
def test_my_appointments_across_barbers(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    first, first_service = barber_setup()
    second, second_service = barber_setup()
    api = login(client_user().telegram_id)
    book(api, first, first_service, at(local_day(3), 11))
    book(api, second, second_service, at(local_day(4), 11))
    barbers = [item["barber"]["slug"] for item in api.get("/api/v1/client/appointments").json()]
    assert barbers == [first.slug, second.slug]


# --- Выходной поверх записей (раздел 4.4) ------------------------------------------


@pytest.mark.django_db
def test_time_off_over_existing_appointments_is_rejected(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    book(login(client_user().telegram_id), workspace, service, at(local_day(3), 11))
    day = local_day(3).isoformat()
    response = login(workspace.owner.telegram_id).post(
        "/api/v1/barber/time-off", {"starts_on": day, "ends_on": day}, format="json"
    )
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "time_off_conflicts"
    assert len(error["details"]["appointments"]) == 1


# --- Двойная запись: база и параллельные запросы --------------------------------------


@pytest.mark.django_db
def test_database_rejects_overlap_even_without_app_checks(barber_setup) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    start = at(local_day(3), 11)
    with tenant.tenant_context(workspace.id):
        client = Client.objects.create(name="Тимур")
        fields = {
            "client": client,
            "service": service,
            "service_name": "x",
            "price": 1,
            "duration_min": 60,
            "start_at": start,
            "end_at": start + timedelta(hours=1),
            "blocked_from": start,
            "blocked_to": start + timedelta(hours=1),
            "status": AppointmentStatus.CONFIRMED,
            "created_by": Party.BARBER,
        }
        Appointment.objects.create(**fields)
        with pytest.raises(IntegrityError), transaction.atomic():
            Appointment.objects.create(
                **{**fields, "start_at": start + timedelta(minutes=30), "end_at": start + timedelta(minutes=90)}
            )


@pytest.mark.django_db(transaction=True)
def test_parallel_requests_book_the_slot_only_once(make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, service = open_barber(make_user, make_workspace)
    attempts = 8
    with tenant.tenant_context(workspace.id):
        clients = [Client.objects.create(name=f"Клиент {n}") for n in range(attempts)]
    start = at(local_day(3), 11)
    barrier = threading.Barrier(attempts)
    results: list[str] = []

    def try_to_book(client: Client) -> None:
        try:
            barrier.wait()
            with tenant.tenant_context(workspace.id):
                create_appointment(
                    workspace=workspace,
                    client=client,
                    service=service,
                    start_at=start,
                    by=Party.CLIENT,
                    actor_telegram_id=None,
                )
            results.append("booked")
        except DomainError as error:
            results.append(error.error_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=try_to_book, args=(client,)) for client in clients]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count("booked") == 1, results
    assert results.count("slot_unavailable") == attempts - 1
    with tenant.tenant_context(workspace.id):
        assert Appointment.objects.filter(status=AppointmentStatus.CONFIRMED).count() == 1


# --- Один перенос клиентом (решение D19) ---------------------------------------------


@pytest.mark.django_db
def test_client_can_reschedule_only_once(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    api = login(client_user().telegram_id)
    appointment_id = book(api, workspace, service, at(local_day(3), 11)).json()["id"]
    assert api.get("/api/v1/client/appointments").json()[0]["can_reschedule"] is True

    first = api.post(
        f"/api/v1/client/appointments/{appointment_id}/reschedule",
        {"start_at": iso(at(local_day(4), 15))},
        format="json",
    )
    assert first.status_code == 200, first.content
    assert first.json()["can_reschedule"] is False

    second = api.post(
        f"/api/v1/client/appointments/{appointment_id}/reschedule",
        {"start_at": iso(at(local_day(5), 15))},
        format="json",
    )
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "reschedule_limit"

    # Отменить после переноса по-прежнему можно (если до визита больше 24 часов).
    cancelled = api.post(f"/api/v1/client/appointments/{appointment_id}/cancel", {}, format="json")
    assert cancelled.json()["status"] == "cancelled"


@pytest.mark.django_db
def test_barber_reschedule_does_not_use_up_client_attempt(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    client_api = login(client_user().telegram_id)
    barber_api = login(workspace.owner.telegram_id)
    appointment_id = book(client_api, workspace, service, at(local_day(3), 11)).json()["id"]

    for days_ahead in (4, 5):  # барбер переносит сколько нужно
        moved = barber_api.post(
            f"/api/v1/barber/appointments/{appointment_id}/reschedule",
            {"start_at": iso(at(local_day(days_ahead), 12))},
            format="json",
        )
        assert moved.status_code == 200, moved.content

    by_client = client_api.post(
        f"/api/v1/client/appointments/{appointment_id}/reschedule",
        {"start_at": iso(at(local_day(6), 15))},
        format="json",
    )
    assert by_client.status_code == 200, by_client.content


# --- Кабинет: отметка прихода из календаря и история клиента ------------------------


@pytest.mark.django_db
def test_barber_marks_attendance_from_calendar_and_sees_client_history(barber_setup, login) -> None:  # type: ignore[no-untyped-def]
    workspace, service = barber_setup()
    user = client_user()
    client_api, barber_api = login(user.telegram_id), login(workspace.owner.telegram_id)
    appointment_id = book(client_api, workspace, service, at(local_day(3), 11)).json()["id"]

    too_early = barber_api.post(
        f"/api/v1/barber/appointments/{appointment_id}/attendance", {"came": False}, format="json"
    )
    assert too_early.json()["error"]["code"] == "mark_too_early"

    begin = timezone.now() - timedelta(hours=3)
    with tenant.tenant_context(workspace.id):
        Appointment.objects.filter(pk=appointment_id).update(
            start_at=begin, end_at=begin + timedelta(hours=1), blocked_from=begin, blocked_to=begin + timedelta(hours=1)
        )
    no_method = barber_api.post(
        f"/api/v1/barber/appointments/{appointment_id}/attendance", {"came": True}, format="json"
    )
    assert no_method.status_code == 400
    done = barber_api.post(
        f"/api/v1/barber/appointments/{appointment_id}/attendance",
        {"came": True, "payment_method": "card"},
        format="json",
    )
    assert done.status_code == 200, done.content
    assert done.json()["status"] == "completed" and done.json()["payment_method"] == "card"

    client_id = done.json()["client"]["id"]
    history = barber_api.get(f"/api/v1/barber/clients/{client_id}/appointments").json()
    assert history["visits"] == 1 and history["total_spent"] == "120000.00"
    assert [item["id"] for item in history["appointments"]] == [appointment_id]

    other_workspace, _ = barber_setup()
    other_api = login(other_workspace.owner.telegram_id)
    assert other_api.get(f"/api/v1/barber/clients/{client_id}/appointments").status_code == 404
