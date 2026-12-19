"""Stage 3: кабинет барбера — профиль, фото, услуги, недельный график, выходные."""

from __future__ import annotations

import itertools
from datetime import timedelta
from io import BytesIO

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from PIL import Image

from apps.catalog.models import Service
from apps.core import tenant
from apps.core.models import TenantModel
from apps.schedule.services import today_for
from apps.workspaces.models import Workspace, WorkspacePhoto

pytestmark = pytest.mark.django_db

_barber_ids = itertools.count(8_000_001)


@pytest.fixture
def barber(login, make_user, make_workspace):  # type: ignore[no-untyped-def]
    """Барбер с кабинетом и API-клиентом от его имени: (client, workspace)."""

    def factory():  # type: ignore[no-untyped-def]
        telegram_id = next(_barber_ids)
        workspace = make_workspace(owner=make_user(telegram_id=telegram_id))
        return login(telegram_id), workspace

    return factory


SERVICE = {"name": "Стрижка", "price": "120000", "duration_min": 60}


# --- Профиль ---------------------------------------------------------------------------


def test_profile_update(barber, settings) -> None:  # type: ignore[no-untyped-def]
    settings.TELEGRAM_BOT_USERNAME = "barberosuz_bot"
    client, _ = barber()
    response = client.patch(
        "/api/v1/barber/profile",
        {
            "display_name": "Азиз Каримов",
            "address": "Ташкент, Чиланзар",
            "latitude": "41.285000",
            "longitude": "69.203000",
            "slug": "Aziz_Cuts",
        },
        format="json",
    )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["slug"] == "aziz_cuts"
    assert body["client_link"] == "https://t.me/barberosuz_bot?start=b_aziz_cuts"
    assert body["status"] == "pending_activation"


def test_profile_rejects_taken_slug_and_bad_values(barber) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    _, other = barber()
    response = client.patch(
        "/api/v1/barber/profile",
        {"slug": other.slug.upper(), "timezone": "Mars/Base", "latitude": "41.1"},
        format="json",
    )
    assert response.status_code == 400
    fields = response.json()["error"]["fields"]
    assert {"slug", "timezone"} <= set(fields)


def test_profile_rejects_reserved_slug(barber) -> None:  # type: ignore[no-untyped-def]
    """barberos.uz/app — это Mini App, а не страница мастера (D44)."""
    client, _ = barber()
    response = client.patch("/api/v1/barber/profile", {"slug": "App"}, format="json")
    assert response.status_code == 400
    assert "slug" in response.json()["error"]["fields"]


def test_status_cannot_be_changed_by_barber(barber) -> None:  # type: ignore[no-untyped-def]
    client, workspace = barber()
    client.patch("/api/v1/barber/profile", {"status": "active"}, format="json")
    workspace.refresh_from_db()
    assert workspace.status == "pending_activation"


# --- Услуги ------------------------------------------------------------------------------


def test_service_crud_and_archive(barber) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    created = client.post("/api/v1/barber/services", SERVICE, format="json")
    assert created.status_code == 201, created.content
    service_id = created.json()["id"]

    changed = client.patch(f"/api/v1/barber/services/{service_id}", {"price": "150000"}, format="json")
    assert changed.json()["price"] == "150000.00"

    assert client.delete(f"/api/v1/barber/services/{service_id}").status_code == 204
    assert client.get("/api/v1/barber/services").json() == []
    assert client.get(f"/api/v1/barber/services/{service_id}").status_code == 404


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({**SERVICE, "duration_min": 3}, "duration_min"),
        ({**SERVICE, "duration_min": 62}, "duration_min"),
        ({**SERVICE, "price": "-1"}, "price"),
        ({**SERVICE, "buffer_after_min": 500}, "buffer_after_min"),
        ({**SERVICE, "prepayment_type": "fixed", "prepayment_value": "200000"}, "prepayment_value"),
        ({**SERVICE, "prepayment_type": "percent", "prepayment_value": "150"}, "prepayment_value"),
        ({**SERVICE, "prepayment_type": "fixed"}, "prepayment_value"),
    ],
)
def test_service_validation(barber, payload, field) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    response = client.post("/api/v1/barber/services", payload, format="json")
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]


def test_prepayment_none_clears_value(barber) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    payload = {**SERVICE, "prepayment_type": "percent", "prepayment_value": "30"}
    service_id = client.post("/api/v1/barber/services", payload, format="json").json()["id"]
    body = client.patch(f"/api/v1/barber/services/{service_id}", {"prepayment_type": "none"}, format="json").json()
    assert body["prepayment_value"] is None


def test_foreign_service_is_invisible(barber) -> None:  # type: ignore[no-untyped-def]
    owner_client, _ = barber()
    other_client, _ = barber()
    service_id = owner_client.post("/api/v1/barber/services", SERVICE, format="json").json()["id"]

    assert other_client.get(f"/api/v1/barber/services/{service_id}").status_code == 404
    assert other_client.patch(f"/api/v1/barber/services/{service_id}", {"price": "1"}, format="json").status_code == 404
    assert other_client.delete(f"/api/v1/barber/services/{service_id}").status_code == 404
    assert other_client.get("/api/v1/barber/services").json() == []


# --- Недельный график ------------------------------------------------------------------


def test_week_schedule_replace(barber) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    week = {
        "days": [
            {"weekday": 0, "start_time": "10:00", "end_time": "20:00", "break_start": "13:00", "break_end": "14:00"},
            {"weekday": 5, "start_time": "11:00", "end_time": "18:00"},
        ]
    }
    assert client.put("/api/v1/barber/schedule", week, format="json").status_code == 200
    days = client.get("/api/v1/barber/schedule").json()["days"]
    assert [day["weekday"] for day in days] == [0, 5]
    assert days[0]["break_start"] == "13:00:00"

    client.put("/api/v1/barber/schedule", {"days": [week["days"][1]]}, format="json")
    assert [day["weekday"] for day in client.get("/api/v1/barber/schedule").json()["days"]] == [5]


@pytest.mark.parametrize(
    "day",
    [
        {"weekday": 0, "start_time": "20:00", "end_time": "10:00"},  # через полночь
        {"weekday": 0, "start_time": "10:00", "end_time": "20:00", "break_start": "09:00", "break_end": "10:30"},
        {"weekday": 0, "start_time": "10:00", "end_time": "20:00", "break_start": "13:00"},
        {"weekday": 7, "start_time": "10:00", "end_time": "20:00"},
    ],
)
def test_week_schedule_validation(barber, day) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    assert client.put("/api/v1/barber/schedule", {"days": [day]}, format="json").status_code == 400


def test_duplicate_weekday_rejected(barber) -> None:  # type: ignore[no-untyped-def]
    client, _ = barber()
    day = {"weekday": 1, "start_time": "10:00", "end_time": "20:00"}
    assert client.put("/api/v1/barber/schedule", {"days": [day, day]}, format="json").status_code == 400


# --- Выходные и отпуска -----------------------------------------------------------------


def test_time_off_add_overlap_and_delete(barber) -> None:  # type: ignore[no-untyped-def]
    client, workspace = barber()
    today = today_for(workspace)
    vacation = {"starts_on": str(today + timedelta(days=10)), "ends_on": str(today + timedelta(days=14))}
    created = client.post("/api/v1/barber/time-off", vacation, format="json")
    assert created.status_code == 201, created.content

    overlap = {"starts_on": str(today + timedelta(days=14)), "ends_on": str(today + timedelta(days=14))}
    response = client.post("/api/v1/barber/time-off", overlap, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "time_off_overlap"

    assert client.delete(f"/api/v1/barber/time-off/{created.json()['id']}").status_code == 204
    assert client.get("/api/v1/barber/time-off").json() == []


def test_time_off_in_past_rejected(barber) -> None:  # type: ignore[no-untyped-def]
    client, workspace = barber()
    yesterday = str(today_for(workspace) - timedelta(days=1))
    response = client.post("/api/v1/barber/time-off", {"starts_on": yesterday, "ends_on": yesterday}, format="json")
    assert response.status_code == 400


def test_foreign_time_off_cannot_be_deleted(barber) -> None:  # type: ignore[no-untyped-def]
    owner_client, workspace = barber()
    other_client, _ = barber()
    day = str(today_for(workspace) + timedelta(days=3))
    time_off_id = owner_client.post(
        "/api/v1/barber/time-off", {"starts_on": day, "ends_on": day}, format="json"
    ).json()["id"]
    assert other_client.delete(f"/api/v1/barber/time-off/{time_off_id}").status_code == 404


# --- Фото ---------------------------------------------------------------------------------


def _jpeg_with_exif(width: int = 2400, height: int = 1200) -> bytes:
    image = Image.new("RGB", (width, height), "#D9AE73")
    exif = image.getexif()
    exif[0x010F] = "SecretPhoneMaker"  # Make — пример метаданных, которые должны исчезнуть
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def _upload(client, data: bytes, name: str = "photo.jpg"):  # type: ignore[no-untyped-def]
    file = SimpleUploadedFile(name, data, content_type="image/jpeg")
    return client.post("/api/v1/barber/photos", {"image": file}, format="multipart")


def test_photo_is_resized_and_stripped_of_exif(barber, settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    settings.MEDIA_ROOT = tmp_path
    client, workspace = barber()
    response = _upload(client, _jpeg_with_exif())
    assert response.status_code == 201, response.content

    with tenant.tenant_context(workspace.id):
        photo = WorkspacePhoto.objects.get()
    with Image.open(photo.image.path) as saved:
        assert max(saved.size) == 1600
        assert len(saved.getexif()) == 0
    assert str(workspace.id) in photo.image.name and "photo" not in photo.image.name.split("/")[-1]


def test_non_image_is_rejected(barber, settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    settings.MEDIA_ROOT = tmp_path
    client, _ = barber()
    response = _upload(client, b"<svg onload=alert(1)>", name="x.svg")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "photo_bad_format"


def test_photo_limit_and_foreign_delete(barber, settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    settings.MEDIA_ROOT = tmp_path
    client, _ = barber()
    other_client, _ = barber()
    small = _jpeg_with_exif(64, 64)
    ids = [_upload(client, small).json()["id"] for _ in range(6)]
    assert _upload(client, small).json()["error"]["code"] == "too_many_photos"

    assert other_client.delete(f"/api/v1/barber/photos/{ids[0]}").status_code == 404
    assert client.delete(f"/api/v1/barber/photos/{ids[0]}").status_code == 204
    assert len(client.get("/api/v1/barber/photos").json()) == 5


# --- Страховка: RLS на каждой таблице барбера ----------------------------------------


def test_every_tenant_table_has_forced_rls() -> None:
    """Новая таблица с workspace_id без миграции RLS — и этот тест падает."""
    tenant_tables = sorted(
        model._meta.db_table for model in apps.get_models() if issubclass(model, TenantModel) and not model._meta.proxy
    )
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity AND relname = ANY(%s)",
            [tenant_tables],
        )
        protected = {row[0] for row in cursor.fetchall()}
    assert tenant_tables, "не найдено ни одной таблицы барбера"
    assert set(tenant_tables) == protected, f"Без RLS: {sorted(set(tenant_tables) - protected)}"


def test_service_table_is_isolated_at_db_level(barber) -> None:  # type: ignore[no-untyped-def]
    client_a, workspace_a = barber()
    client_b, _ = barber()
    client_a.post("/api/v1/barber/services", SERVICE, format="json")
    client_b.post("/api/v1/barber/services", SERVICE, format="json")
    with tenant.tenant_context(workspace_a.id):
        assert Service.all_tenants.count() == 1  # RLS: строки барбера B не видны даже без фильтра
    assert Workspace.objects.count() == 2
