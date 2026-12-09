from __future__ import annotations

import pytest
from django.db import DatabaseError, transaction

from apps.audit.models import AuditEvent
from apps.core.logging import redact


@pytest.mark.django_db
def test_login_and_settings_change_are_audited(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace(owner=make_user(telegram_id=4001))
    client = login(4001)
    client.patch("/api/v1/barber/booking-settings", {"min_lead_min": 120}, format="json")

    actions = list(AuditEvent.objects.order_by("created_at").values_list("action", flat=True))
    assert "auth.session_created" in actions
    change = AuditEvent.objects.get(action="booking_settings.updated")
    assert change.details == {"before": {"min_lead_min": 60}, "after": {"min_lead_min": 120}}
    assert change.request_id


@pytest.mark.django_db
def test_audit_is_append_only() -> None:
    event = AuditEvent.objects.create(action="test.event")
    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).update(action="changed")
    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).delete()


def test_bot_token_is_redacted_from_logs() -> None:
    line = "POST https://api.telegram.org/bot123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw/sendMessage"
    assert "AAHdqTcv" not in redact(line)
    assert "Bearer [REDACTED]" in redact("Authorization: Bearer abc.def-123")


@pytest.mark.django_db
def test_health_endpoints(api) -> None:  # type: ignore[no-untyped-def]
    assert api.get("/health/live").status_code == 200
    ready = api.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"
    assert ready["X-Request-ID"]
