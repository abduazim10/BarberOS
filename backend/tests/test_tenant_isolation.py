"""Изоляция данных барберов: менеджеры (уровень приложения) и RLS (уровень БД)."""

from __future__ import annotations

import psycopg
import pytest
from django.db import DatabaseError, connection, transaction

from apps.core import tenant
from apps.core.ids import uuid7
from apps.core.tenant import TenantContextMissing, TenantMismatch
from apps.workspaces.models import BookingSettings, Workspace

pytestmark = pytest.mark.django_db


def _count_rows_raw() -> int:
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM workspaces_bookingsettings")
        return cursor.fetchone()[0]


def test_tests_run_as_role_subject_to_rls() -> None:
    """Если тесты идут под суперпользователем, RLS не проверяется вообще — падаем явно."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        is_super, bypass = cursor.fetchone()
    assert not is_super and not bypass, "Запускайте тесты ролью без SUPERUSER и BYPASSRLS (barberos_owner)"


def test_manager_without_context_fails_closed(make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace()
    with pytest.raises(TenantContextMissing):
        list(BookingSettings.objects.all())


def test_manager_sees_only_current_workspace(make_workspace) -> None:  # type: ignore[no-untyped-def]
    a, b = make_workspace(), make_workspace()
    with tenant.tenant_context(a.id):
        assert [s.workspace_id for s in BookingSettings.objects.all()] == [a.id]
    with tenant.tenant_context(b.id):
        assert [s.workspace_id for s in BookingSettings.objects.all()] == [b.id]


def test_rls_hides_all_rows_without_context(make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace(), make_workspace()
    assert _count_rows_raw() == 0


def test_rls_shows_only_current_workspace_even_for_raw_sql(make_workspace) -> None:  # type: ignore[no-untyped-def]
    a, _ = make_workspace(), make_workspace()
    with tenant.tenant_context(a.id):
        assert _count_rows_raw() == 1
        # Платформенный менеджер не обходит RLS: БД всё равно отдаёт только строки A.
        assert BookingSettings.all_tenants.count() == 1


def test_rls_blocks_writing_rows_of_another_workspace(make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    a = make_workspace()
    b = Workspace.objects.create(owner=make_user(), slug="other_ws", display_name="B")
    with tenant.tenant_context(a.id), pytest.raises(DatabaseError) as error, transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO workspaces_bookingsettings "
                "(id, created_at, updated_at, slot_step_min, min_lead_min, max_advance_days, workspace_id) "
                "VALUES (%s, now(), now(), 15, 60, 30, %s)",
                [str(uuid7()), str(b.id)],
            )
    # Проверяем код ошибки, а не текст: текст зависит от языка сервера (lc_messages).
    # 42501 = insufficient_privilege. Тесты идут под владельцем таблицы, у которого есть все права,
    # поэтому этот код здесь может дать только политика RLS.
    assert isinstance(error.value.__cause__, psycopg.Error) and error.value.__cause__.sqlstate == "42501"


def test_rls_update_of_foreign_rows_touches_nothing(make_workspace) -> None:  # type: ignore[no-untyped-def]
    a, b = make_workspace(), make_workspace()
    with tenant.tenant_context(a.id):
        assert BookingSettings.all_tenants.filter(workspace_id=b.id).update(slot_step_min=60) == 0
    with tenant.tenant_context(b.id):
        assert BookingSettings.objects.get().slot_step_min == 15


def test_model_refuses_to_save_foreign_workspace_row(make_workspace) -> None:  # type: ignore[no-untyped-def]
    a, b = make_workspace(), make_workspace()
    with tenant.tenant_context(b.id):
        foreign = BookingSettings.objects.get()
    with tenant.tenant_context(a.id), pytest.raises(TenantMismatch):
        foreign.save()


# --- Через API ------------------------------------------------------------------


def test_barber_reads_and_updates_only_own_settings(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    a = make_workspace(owner=make_user(telegram_id=3001))
    b = make_workspace(owner=make_user(telegram_id=3002))
    client_a = login(3001)

    response = client_a.patch("/api/v1/barber/booking-settings", {"slot_step_min": 30}, format="json")
    assert response.status_code == 200
    assert response.json()["slot_step_min"] == 30

    with tenant.tenant_context(a.id):
        assert BookingSettings.objects.get().slot_step_min == 30
    with tenant.tenant_context(b.id):
        assert BookingSettings.objects.get().slot_step_min == 15


def test_client_without_workspace_cannot_use_barber_api(login) -> None:  # type: ignore[no-untyped-def]
    response = login(3003).get("/api/v1/barber/booking-settings")
    assert response.status_code == 403


def test_stopped_barber_is_blocked(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace(owner=make_user(telegram_id=3004), status="stopped")
    response = login(3004).get("/api/v1/barber/booking-settings")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "subscription_stopped"


def test_settings_validation(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace(owner=make_user(telegram_id=3005))
    response = login(3005).patch("/api/v1/barber/booking-settings", {"slot_step_min": 7}, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "slot_step_min" in response.json()["error"]["fields"]


def test_workspace_id_in_payload_is_ignored(login, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    make_workspace(owner=make_user(telegram_id=3006))
    b = make_workspace()
    client = login(3006)
    client.patch("/api/v1/barber/booking-settings", {"workspace": str(b.id), "slot_step_min": 45}, format="json")
    with tenant.tenant_context(b.id):
        assert BookingSettings.objects.get().slot_step_min == 15
