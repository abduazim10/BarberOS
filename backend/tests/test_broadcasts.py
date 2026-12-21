"""Этап 20: рассылка барбера клиентам (D59)."""

from __future__ import annotations

import pytest

from apps.audit.models import AuditEvent
from apps.clients.models import Client
from apps.core import tenant
from apps.notifications.models import Notification, NotificationKind
from tests.test_booking import client_user, open_barber


@pytest.mark.django_db
def test_broadcast_reaches_telegram_clients_twice_a_day(make_user, make_workspace, login) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = open_barber(make_user, make_workspace)
    assert workspace.owner is not None
    fan, other, blocked_one = client_user(), client_user(), client_user()
    with tenant.tenant_context(workspace.id):
        first = Client.objects.create(name="Акмал", telegram_user=fan)
        second = Client.objects.create(name="Бобур", telegram_user=other)
        Client.objects.create(name="Без Telegram", phone="+998900000001")
        Client.objects.create(name="Заблокирован", telegram_user=blocked_one, is_blocked=True)
    api = login(workspace.owner.telegram_id)

    assert api.get("/api/v1/barber/broadcasts").json()["reachable"] == 2
    everyone = api.post("/api/v1/barber/broadcasts", {"text": "Скидка <20%> в пятницу"}, format="json")
    assert everyone.status_code == 201 and everyone.json()["recipients"] == 2
    message = Notification.objects.get(recipient=fan, kind=NotificationKind.BROADCAST)
    assert "Скидка &lt;20%&gt; в пятницу" in message.text and workspace.display_name in message.text

    chosen = api.post(
        "/api/v1/barber/broadcasts", {"text": "Только вам", "client_ids": [str(second.id)]}, format="json"
    )
    assert chosen.json()["recipients"] == 1
    assert not Notification.objects.filter(recipient=fan, text__contains="Только вам").exists()

    third = api.post("/api/v1/barber/broadcasts", {"text": "Ещё", "client_ids": [str(first.id)]}, format="json")
    assert third.status_code == 429 and third.json()["error"]["code"] == "broadcast_limit"
    assert api.get("/api/v1/barber/broadcasts").json()["left_today"] == 0
    assert AuditEvent.objects.filter(action="clients.broadcast_sent", workspace_id=workspace.id).count() == 2
    assert api.post("/api/v1/barber/broadcasts", {"text": "   "}, format="json").status_code == 400
