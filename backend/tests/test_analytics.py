"""Stage 8: финансы и метрики на эталонных данных (раздел 5.2).

Эталонная неделя — понедельник 2 ноября … воскресенье 8 ноября 2026, Ташкент.
График Пн–Пт 10:00–19:00 с перерывом 13:00–14:00 (480 минут в день), в пятницу выходной.
Все ожидаемые цифры посчитаны вручную и записаны в тесте ниже.
"""

from __future__ import annotations

import itertools
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core import tenant
from apps.finance.models import Expense, MoneyEntry, MoneyKind, MoneyMethod
from apps.schedule.models import TimeOff, WorkPattern
from apps.workspaces.models import Workspace, WorkspaceStatus

pytestmark = pytest.mark.django_db

TASHKENT = ZoneInfo("Asia/Tashkent")
MONDAY = date(2026, 11, 2)
SUNDAY = date(2026, 11, 8)
_ids = itertools.count(9_900_001)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=TASHKENT)


def day(offset: int) -> date:
    return MONDAY + timedelta(days=offset)


class Ledger:
    """Создаёт записи и деньги напрямую — так проще описать прошлую неделю."""

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def visit(
        self, client: Client, service: Service, start: datetime, status: str, cancelled_by: str = ""
    ) -> Appointment:
        end = start + timedelta(minutes=service.duration_min)
        return Appointment.objects.create(
            client=client,
            service=service,
            service_name=service.name,
            price=service.price,
            duration_min=service.duration_min,
            start_at=start,
            end_at=end,
            blocked_from=start,
            blocked_to=end,
            status=status,
            created_by=Party.CLIENT,
            cancelled_by=cancelled_by,
        )

    def money(
        self, appointment: Appointment, kind: str, amount: int, when: datetime, method: str = MoneyMethod.CASH
    ) -> None:
        MoneyEntry.objects.create(appointment=appointment, kind=kind, method=method, amount=amount, occurred_at=when)


@pytest.fixture
def reference_week(make_user, make_workspace):  # type: ignore[no-untyped-def]
    workspace = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    with tenant.tenant_context(workspace.id):
        for weekday in range(5):
            WorkPattern.objects.create(
                weekday=weekday, start_time=time(10), end_time=time(19), break_start=time(13), break_end=time(14)
            )
        TimeOff.objects.create(starts_on=day(4), ends_on=day(4))  # пятница — выходной
        haircut = Service.objects.create(name="Стрижка", price=100000, duration_min=60)
        beard = Service.objects.create(name="Борода", price=50000, duration_min=30)
        c1, c2, c3 = (Client.objects.create(name=name) for name in ("Акмал", "Бобур", "Сардор"))
        book = Ledger(workspace)

        # До периода: первый визит Акмала — значит, в этой неделе он «повторный».
        earlier = book.visit(c1, haircut, at(date(2026, 10, 20), 11), AppointmentStatus.COMPLETED)
        book.money(earlier, MoneyKind.PAYMENT, 100000, at(date(2026, 10, 20), 12))

        v1 = book.visit(c1, haircut, at(day(0), 11), AppointmentStatus.COMPLETED)
        book.money(v1, MoneyKind.PAYMENT, 100000, at(day(0), 12))
        v2 = book.visit(c2, haircut, at(day(1), 11), AppointmentStatus.COMPLETED)
        book.money(v2, MoneyKind.PREPAYMENT, 30000, at(day(0), 20), MoneyMethod.CARD_TRANSFER)
        book.money(v2, MoneyKind.PAYMENT, 70000, at(day(1), 12), MoneyMethod.CARD)
        v3 = book.visit(c3, beard, at(day(2), 11), AppointmentStatus.COMPLETED)
        book.money(v3, MoneyKind.PAYMENT, 50000, at(day(2), 12))
        v4 = book.visit(c2, beard, at(day(2), 15), AppointmentStatus.COMPLETED)
        book.money(v4, MoneyKind.PAYMENT, 50000, at(day(2), 16))
        book.visit(c1, haircut, at(day(3), 11), AppointmentStatus.NO_SHOW)
        book.visit(c3, haircut, at(day(3), 15), AppointmentStatus.CANCELLED, Party.CLIENT)
        v7 = book.visit(c2, haircut, at(day(4), 11), AppointmentStatus.CANCELLED, Party.BARBER)
        book.money(v7, MoneyKind.PREPAYMENT, 30000, at(day(3), 9), MoneyMethod.CARD_TRANSFER)
        book.money(v7, MoneyKind.REFUND, 30000, at(day(4), 10), MoneyMethod.CARD_TRANSFER)
        book.visit(c3, beard, at(day(4), 15), AppointmentStatus.EXPIRED, Party.SYSTEM)

        Expense.objects.create(amount=200000, category="rent", occurred_on=day(1))
        Expense.objects.create(amount=10000, category="tools", occurred_on=SUNDAY + timedelta(days=1))  # после периода
    return workspace


def test_reference_week_metrics(reference_week, login) -> None:  # type: ignore[no-untyped-def]
    api = login(reference_week.owner.telegram_id)
    data = api.get("/api/v1/barber/analytics", {"date_from": MONDAY.isoformat(), "date_to": SUNDAY.isoformat()}).json()

    # Деньги: предоплаты 30 000 + 30 000; оплаты 100 000 + 70 000 + 50 000 + 50 000.
    assert data["income_prepayments"] == "60000"
    assert data["income_payments"] == "270000"
    assert data["income"] == "330000"
    assert data["refunds"] == {"amount": "30000", "clients": 1}
    assert data["expenses"] == "200000"
    assert data["profit"] == "100000"  # 330 000 − 30 000 − 200 000

    assert data["appointments"] == {
        "total": 8,
        "completed": 4,
        "no_show": 1,
        "cancelled_by_client": 1,
        "cancelled_by_barber": 1,
        "expired": 1,
        "upcoming": 0,
    }
    # (100 000 + 100 000 + 50 000 + 50 000) / 4 завершённых.
    assert data["average_check"] == "75000"
    # Бобур и Сардор пришли впервые; Акмал был в октябре.
    assert data["clients"] == {"new": 2, "returning": 1}
    # Рабочие минуты: 4 дня × 480 (пятница — выходной). Заняты: 60 + 60 + 30 + 30.
    assert data["load"] == {"booked_minutes": 180, "working_minutes": 1920, "percent": 9}

    assert [(row["name"], row["count"], row["revenue"]) for row in data["top_services"]["by_count"]] == [
        ("Стрижка", 2, "200000"),
        ("Борода", 2, "100000"),
    ]
    assert data["top_services"]["by_revenue"][0]["name"] == "Стрижка"


def test_single_day_period(reference_week, login) -> None:  # type: ignore[no-untyped-def]
    api = login(reference_week.owner.telegram_id)
    wednesday = day(2).isoformat()
    data = api.get("/api/v1/barber/analytics", {"date_from": wednesday, "date_to": wednesday}).json()
    assert data["income"] == "100000"
    assert data["appointments"]["completed"] == 2
    assert data["load"] == {"booked_minutes": 60, "working_minutes": 480, "percent": 13}


def test_operations_list_and_expenses(reference_week, login) -> None:  # type: ignore[no-untyped-def]
    api = login(reference_week.owner.telegram_id)
    operations = api.get(
        "/api/v1/barber/operations", {"date_from": MONDAY.isoformat(), "date_to": SUNDAY.isoformat()}
    ).json()
    kinds = sorted(item["type"] for item in operations)
    assert kinds == ["expense", "payment", "payment", "payment", "payment", "prepayment", "prepayment", "refund"]
    refund = next(item for item in operations if item["type"] == "refund")
    assert refund["client"] == "Бобур" and refund["service"] == "Стрижка"

    created = api.post(
        "/api/v1/barber/expenses",
        {"amount": "45000", "category": "supplies", "occurred_on": day(3).isoformat()},
        format="json",
    )
    assert created.status_code == 201, created.content
    after = api.get("/api/v1/barber/analytics", {"date_from": MONDAY.isoformat(), "date_to": SUNDAY.isoformat()}).json()
    assert after["expenses"] == "245000" and after["profit"] == "55000"

    assert api.delete(f"/api/v1/barber/expenses/{created.json()['id']}").status_code == 204
    bad = api.post(
        "/api/v1/barber/expenses", {"amount": "0", "category": "food", "occurred_on": "2026-11-03"}, format="json"
    )
    assert bad.status_code == 400 and {"amount", "category"} <= set(bad.json()["error"]["fields"])


def test_other_barber_sees_nothing_and_cannot_delete(reference_week, login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    other = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    other_api = login(other.owner.telegram_id)
    period = {"date_from": MONDAY.isoformat(), "date_to": SUNDAY.isoformat()}

    data = other_api.get("/api/v1/barber/analytics", period).json()
    assert data["income"] == "0" and data["appointments"]["total"] == 0 and data["expenses"] == "0"
    assert other_api.get("/api/v1/barber/operations", period).json() == []

    with tenant.tenant_context(reference_week.id):
        expense_id = Expense.objects.get(category="rent").id
    assert other_api.delete(f"/api/v1/barber/expenses/{expense_id}").status_code == 404


def test_period_validation(reference_week, login) -> None:  # type: ignore[no-untyped-def]
    api = login(reference_week.owner.telegram_id)
    assert api.get("/api/v1/barber/analytics", {"date_from": "2026-11-08", "date_to": "2026-11-01"}).status_code == 400
    assert api.get("/api/v1/barber/analytics", {"date_from": "2025-01-01", "date_to": "2026-11-01"}).status_code == 400
    assert api.get("/api/v1/barber/analytics").status_code == 400


def test_money_entry_decimal_amounts_round_to_whole_sum() -> None:
    from apps.finance.analytics import _money_str

    assert _money_str(Decimal("74999.50")) == "75000"
    assert _money_str(Decimal("0")) == "0"
