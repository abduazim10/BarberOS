"""Интерфейсы (D62): выбор мастера видят клиенты; фото и раздел услуги, обложка шопа, удаление файлов."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.adminpanel.deletion import delete_workspace_data
from apps.bot import flows
from apps.catalog.models import Service
from apps.core import tenant

from .test_barber_setup import _jpeg_with_exif
from .test_shops import admin, join, new_shop, open_for_booking, person  # noqa: F401  (admin — фикстура)

pytestmark = pytest.mark.django_db
PROFILE = "/api/v1/barber/profile"


def image() -> dict[str, SimpleUploadedFile]:
    return {"image": SimpleUploadedFile("x.jpg", _jpeg_with_exif(64, 64), content_type="image/jpeg")}


def files(root: Path) -> list[Path]:
    return [path for path in root.rglob("*") if path.is_file()]


def test_master_picks_theme_and_clients_see_it(admin, login) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    shop, owner_space = new_shop()
    open_for_booking(owner_space, 100_000)
    assert owner_space.owner is not None
    owner, client = login(owner_space.owner.telegram_id), login(person().telegram_id)
    card, shop_card = f"/api/v1/client/barbers/{owner_space.slug}", f"/api/v1/client/shops/{shop.slug}"

    assert owner.get(PROFILE).json()["theme"] == ""  # не выбран — кабинет предложит выбор
    assert client.get(card).json()["theme"] == "night"
    assert "theme" not in flows.mini_app_url(mode="client", barber=owner_space.slug, theme=owner_space.theme)

    for wrong in ("", "classic"):
        assert owner.patch(PROFILE, {"theme": wrong}, format="json").status_code == 400
    assert owner.patch(PROFILE, {"theme": "nude"}, format="json").json()["theme"] == "nude"
    assert client.get(card).json()["theme"] == "nude"
    assert client.get(shop_card).json()["theme"] == "nude"

    member = join(shop)  # новый мастер салона начинает с вида салона и может его сменить
    assert member.theme == "nude" and member.owner is not None
    login(member.owner.telegram_id).patch(PROFILE, {"theme": "dawn"}, format="json")
    member.refresh_from_db()
    owner_space.refresh_from_db()
    assert (member.theme, owner_space.theme) == ("dawn", "nude")


def test_service_photo_category_and_files(  # type: ignore[no-untyped-def]
    admin,  # noqa: F811
    login,
    settings,
    tmp_path,
    django_capture_on_commit_callbacks,
) -> None:
    settings.MEDIA_ROOT = tmp_path
    shop, space = new_shop()
    open_for_booking(space, 100_000)
    assert space.owner is not None
    owner, client = login(space.owner.telegram_id), login(person().telegram_id)
    with tenant.tenant_context(space.id):
        service_id = Service.objects.get().id
    url = f"/api/v1/barber/services/{service_id}"

    assert owner.patch(url, {"category": "  Уход  за   лицом "}, format="json").json()["category"] == "Уход за лицом"
    with django_capture_on_commit_callbacks(execute=True):
        first = owner.post(f"{url}/photo", image(), format="multipart").json()["photo"]
    with django_capture_on_commit_callbacks(execute=True):
        second = owner.post(f"{url}/photo", image(), format="multipart").json()["photo"]
    assert first != second and len(files(tmp_path)) == 1  # новое имя, старый файл удалён

    shown = client.get(f"/api/v1/client/barbers/{space.slug}").json()["services"][0]
    assert (shown["photo"], shown["category"]) == (second, "Уход за лицом")

    assert owner.post("/api/v1/barber/shop/photo", image(), format="multipart").json()["photo"]
    assert client.get(f"/api/v1/client/shops/{shop.slug}").json()["photo"]
    with django_capture_on_commit_callbacks(execute=True):
        assert owner.delete("/api/v1/barber/shop/photo").json()["photo"] is None
    assert len(files(tmp_path)) == 1

    member = join(shop)
    assert member.owner is not None
    assert (
        login(member.owner.telegram_id).post("/api/v1/barber/shop/photo", image(), format="multipart").status_code
        == 404
    )  # обложку меняет только владелец

    with django_capture_on_commit_callbacks(execute=True):
        assert owner.delete(f"{url}/photo").json()["photo"] is None
    assert files(tmp_path) == []
    with django_capture_on_commit_callbacks(execute=True):
        owner.post(f"{url}/photo", image(), format="multipart")
    with django_capture_on_commit_callbacks(execute=True):
        delete_workspace_data(member)
    assert len(files(tmp_path)) == 1  # чужие файлы не тронуты
    space.refresh_from_db()
    with django_capture_on_commit_callbacks(execute=True):
        delete_workspace_data(space)
    assert files(tmp_path) == []


def test_bot_words_fit_both_barbers_and_salons() -> None:
    """Бот один на всех: мастеру маникюра нельзя писать «барбер» и «барбершоп» (D64)."""
    from apps.bot.texts import TEXTS

    for key, variants in TEXTS.items():
        for text in variants.values():
            words = text.replace("{barber}", "").lower()
            assert "barber" not in words and "барбер" not in words, key
