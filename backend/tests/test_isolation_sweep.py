"""Раздел 8, п. 3: барбер A не может прочитать или изменить данные барбера B «ни через один endpoint».

Тест сам находит все адреса кабинета барбера с ID в пути (/api/v1/barber/.../<uuid:...>)
и стучится в каждый с ID чужих данных всеми методами. Новый адрес с незнакомым параметром
роняет тест — значит, его нужно добавить сюда, а не забыть.
"""

from __future__ import annotations

import itertools
import re
from datetime import date, timedelta
from uuid import UUID

import pytest
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone

from apps.booking.models import Appointment, Party
from apps.catalog.models import Promo, Service
from apps.clients.models import Client
from apps.core import tenant
from apps.finance.models import Expense
from apps.schedule.models import TimeOff
from apps.workspaces.models import WorkspacePhoto, WorkspaceStatus

pytestmark = pytest.mark.django_db

_ids = itertools.count(6_600_001)
METHODS = ("get", "post", "patch", "put", "delete")
# 404 — «не найдено» (ID чужой), 405 — метод не поддерживается, 400 — тело запроса
# отклонено раньше поиска объекта. Ни один из этих ответов не раскрывает чужие данные.
SAFE_STATUSES = {400, 404, 405}
# Правильные тела запросов для действий: иначе адрес отклонит пустое тело (400) раньше,
# чем дойдёт до поиска объекта, и тест не проверит главное — поиск по чужому ID.
ACTION_BODIES: dict[str, dict[str, object]] = {
    "reschedule": {"start_at": (timezone.now() + timedelta(days=5)).replace(microsecond=0).isoformat()},
    "cancel": {"reason": "Проверка"},
    "attendance": {"came": False},
    "payment": {"arrived": True},
}


def barber_routes() -> list[tuple[str, list[str]]]:
    """Шаблоны адресов /api/v1/barber/... с uuid-параметрами."""
    found: list[tuple[str, list[str]]] = []

    def walk(patterns: list[URLPattern | URLResolver], prefix: str) -> None:
        for entry in patterns:
            route = prefix + str(entry.pattern)
            if isinstance(entry, URLResolver):
                walk(entry.url_patterns, route)
            elif route.startswith("api/v1/barber/"):
                params = re.findall(r"<uuid:(\w+)>", route)
                if params:
                    found.append((route, params))

    walk(get_resolver().url_patterns, "")
    return found


def test_barber_cannot_reach_another_barbers_objects_anywhere(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    victim = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    intruder = make_workspace(owner=make_user(telegram_id=next(_ids)), status=WorkspaceStatus.ACTIVE)
    start = timezone.now() + timedelta(days=3)
    with tenant.tenant_context(victim.id):
        client = Client.objects.create(name="Тимур", phone="+998901112233")
        service = Service.objects.create(name="Стрижка", price=100000, duration_min=60)
        appointment = Appointment.objects.create(
            client=client,
            service=service,
            service_name="Стрижка",
            price=100000,
            duration_min=60,
            start_at=start,
            end_at=start + timedelta(hours=1),
            blocked_from=start,
            blocked_to=start + timedelta(hours=1),
            created_by=Party.CLIENT,
        )
        ids = {
            "appointment_id": appointment.id,
            "client_id": client.id,
            "service_id": service.id,
            "promo_id": Promo.objects.create(title="Скидка", kind="percent", value=10).id,
            "photo_id": WorkspacePhoto.objects.create(image="workspaces/x/photo.jpg").id,
            "time_off_id": TimeOff.objects.create(
                starts_on=date.today() + timedelta(days=30), ends_on=date.today() + timedelta(days=30)
            ).id,
            "expense_id": Expense.objects.create(amount=1000, category="other", occurred_on=date.today()).id,
            "workspace_id": victim.id,
        }
    before = _snapshot(victim.id)
    api = login(intruder.owner.telegram_id)

    routes = barber_routes()
    assert len(routes) >= 12, routes  # sanity: адреса действительно нашлись
    for route, params in routes:
        unknown = [name for name in params if name not in ids]
        assert not unknown, f"Добавьте в тест данные для параметров {unknown} ({route})"
        url = "/" + re.sub(r"<uuid:(\w+)>", lambda match: str(ids[match.group(1)]), route)
        body = ACTION_BODIES.get(route.rstrip("/").rsplit("/", 1)[-1], {})
        statuses = {method: getattr(api, method)(url, body, format="json").status_code for method in METHODS}
        assert set(statuses.values()) <= SAFE_STATUSES, f"{url}: {statuses}"
        assert 404 in statuses.values(), f"{url}: ни один метод не ответил 404 — {statuses}"

    assert _snapshot(victim.id) == before  # чужие данные не изменились


def _snapshot(workspace_id: UUID) -> dict[str, object]:
    with tenant.tenant_context(workspace_id):
        appointment = Appointment.objects.get()
        return {
            "appointment": (appointment.status, appointment.start_at, appointment.version),
            "client": tuple(Client.objects.values_list("name", "is_blocked", "notes", "telegram_user_id")),
            "services": tuple(Service.objects.values_list("name", "price", "archived_at")),
            "photos": WorkspacePhoto.objects.count(),
            "time_off": TimeOff.objects.count(),
            "expenses": Expense.objects.count(),
            "promos": tuple(Promo.objects.values_list("title", "value", "is_active")),
        }


def test_phone_numbers_are_masked_in_logs() -> None:
    from apps.core.logging import redact

    assert redact("контакт +998901234567 сохранён") == "контакт +99890*****67 сохранён"
    assert redact("tg 1234567890, сумма 1500000") == "tg 1234567890, сумма 1500000"  # ID и суммы не трогаем


def test_bot_rate_limiter_window() -> None:
    from apps.bot.throttling import RateLimiter

    now = [0.0]
    limiter = RateLimiter(limit=3, window_seconds=10, clock=lambda: now[0])
    assert [limiter.allow(1) for _ in range(4)] == [True, True, True, False]
    assert limiter.allow(2) is True  # у другого человека свой счётчик
    now[0] = 11.0
    assert limiter.allow(1) is True  # окно прошло


def test_queue_health_reports_stuck_messages(api, make_user) -> None:  # type: ignore[no-untyped-def]
    from apps.notifications.models import Notification

    assert api.get("/health/queue").json()["status"] == "ok"
    user = make_user()
    Notification.objects.create(
        recipient=user,
        chat_id=user.telegram_id,
        kind="confirmed",
        text="x",
        send_after=timezone.now() - timedelta(minutes=10),
    )
    stuck = api.get("/health/queue")
    assert stuck.status_code == 503 and stuck.json()["overdue"] == 1
