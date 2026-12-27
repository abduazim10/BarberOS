"""Этап 12: сайт — главная SalonOS и страница мастера barberos.uz/<адрес> (D44)."""

from __future__ import annotations

import re
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.staticfiles import finders
from django.core.files.base import ContentFile
from django.test import Client
from django.utils import timezone

from apps.booking.models import Appointment, Party
from apps.booking.services import mark_attendance
from apps.catalog.models import Service
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.reviews.services import PUBLIC_RATING_MIN_COUNT, add_review_text, rate_visit
from apps.schedule.models import WorkPattern
from apps.workspaces.invites import generate_unique_slug
from apps.workspaces.models import RESERVED_SLUGS, SALON_THEMES, Plan, PlanCode, Theme, Workspace, WorkspaceStatus

from .test_barber_setup import _jpeg_with_exif
from .test_notifications import at, book, card, client_user, open_barber

pytestmark = pytest.mark.django_db


@pytest.fixture
def site(settings) -> Client:  # type: ignore[no-untyped-def]
    settings.TELEGRAM_BOT_USERNAME = "barberosuz_bot"
    settings.ADMIN_CONTACT_USERNAME = "barberos_admin"
    return Client()


def html(response) -> str:  # type: ignore[no-untyped-def]
    return response.content.decode()


# --- Главная -----------------------------------------------------------------------------


def test_landing_shows_plans_and_contact(site) -> None:  # type: ignore[no-untyped-def]
    Plan.objects.update_or_create(
        code=PlanCode.TARIFF_1, defaults={"name": "Тариф 1", "price": Decimal("69000"), "has_prepayment": False}
    )
    Plan.objects.update_or_create(
        code=PlanCode.TARIFF_2, defaults={"name": "Тариф 2", "price": Decimal("0"), "has_prepayment": True}
    )
    response = site.get("/")
    assert response.status_code == 200
    page = html(response)
    assert "Запись к\u00a0мастеру" in page
    assert "69 000 сум" in page
    assert "Подключить барбера" in page
    assert "Тариф 2" not in page  # тариф с предоплатой на сайте пока не показываем
    assert "предоплат" not in page.lower()  # и нигде на главной о ней не говорим
    assert 'href="https://t.me/barberos_admin"' in page
    assert 'property="og:title"' in page


def test_landing_in_uzbek(site) -> None:  # type: ignore[no-untyped-def]
    page = html(site.get("/?lang=uz"))
    assert '<html lang="uz">' in page
    assert "Masterga yozilish" in page
    assert "oldindan to‘lov" not in page


def test_unknown_language_falls_back_to_russian(site) -> None:  # type: ignore[no-untyped-def]
    assert '<html lang="ru">' in html(site.get("/?lang=en"))


def test_old_mini_app_links_redirect_to_app(site) -> None:  # type: ignore[no-untyped-def]
    """Меню и кнопки, выданные ботом до переезда Mini App на /app/, продолжают работать."""
    response = site.get("/?mode=client&barber=aziz")
    assert response.status_code == 302
    assert response["Location"] == "/app/?mode=client&barber=aziz"


def test_api_and_health_are_not_taken_by_site(site) -> None:  # type: ignore[no-untyped-def]
    assert site.get("/health/live").status_code == 200
    assert site.get("/api/v1/barber/profile").status_code == 401


# --- Страница мастера ----------------------------------------------------------------------


def test_barber_page_shows_public_info_and_book_link(site, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = open_barber(make_user, make_workspace)
    workspace.display_name = "Aziz Cuts"
    workspace.address = "Ташкент, Чиланзар"
    workspace.latitude, workspace.longitude = Decimal("41.285"), Decimal("69.203")
    workspace.save()
    with tenant.tenant_context(workspace.id):
        Service.objects.create(name="Борода", price=70000, duration_min=30, is_active=False)
        WorkPattern.objects.filter(weekday=6).delete()

    response = site.get(f"/{workspace.slug.upper()}")  # адрес без учёта регистра, как в боте
    assert response.status_code == 200
    page = html(response)
    assert "<title>Aziz Cuts — запись онлайн в Telegram</title>" in page
    assert "Стрижка" in page and "120 000 сум" in page
    assert "Борода" not in page  # выключенная услуга не видна
    assert f"https://t.me/barberosuz_bot?start=b_{workspace.slug}" in page
    assert f'data-start="b_{workspace.slug}"' in page
    assert "Ташкент, Чиланзар" in page and "yandex" in page
    assert "10:00–20:00" in page and "выходной" in page  # воскресенье без графика


@pytest.mark.parametrize("status", sorted(set(WorkspaceStatus) - {WorkspaceStatus.ACTIVE}))
def test_inactive_barber_page_is_not_found(site, make_user, make_workspace, status) -> None:  # type: ignore[no-untyped-def]
    workspace = make_workspace(owner=make_user(), status=status)
    response = site.get(f"/{workspace.slug}")
    assert response.status_code == 404
    assert "Страница не найдена" in html(response)


def test_unknown_slug_is_not_found(site) -> None:  # type: ignore[no-untyped-def]
    assert site.get("/no_such_barber").status_code == 404


def test_barber_page_shows_only_own_services(site, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    first, _ = open_barber(make_user, make_workspace)
    second, _ = open_barber(make_user, make_workspace)
    with tenant.tenant_context(second.id):
        Service.objects.create(name="Королевское бритьё", price=90000, duration_min=45)
    assert "Королевское бритьё" not in html(site.get(f"/{first.slug}"))
    assert "Королевское бритьё" in html(site.get(f"/{second.slug}"))


def test_barber_page_hides_schedule_break_when_absent(site, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = open_barber(make_user, make_workspace)
    with tenant.tenant_context(workspace.id):
        WorkPattern.objects.filter(weekday=0).update(break_start=time(13), break_end=time(14))
    page = html(site.get(f"/{workspace.slug}"))
    assert "перерыв 13:00–14:00" in page
    assert page.count("перерыв") == 1


def test_barber_page_shows_rating_and_visible_reviews(site, make_user, make_workspace) -> None:  # type: ignore[no-untyped-def]
    workspace, service = open_barber(make_user, make_workspace)
    texts = ["Скрытый отзыв", "Отлично подстриг", "", "Всё понравилось", "Приду ещё", "Спасибо"]
    for index, text in enumerate(texts):
        appointment = book(
            workspace,
            service,
            card(workspace, client_user(), f"Тимур Каримов {index}"),
            at(3, 11 + index),
            Party.CLIENT,
        )
        start = timezone.now() - timedelta(hours=2 * (index + 1))  # визиты в прошлом, не пересекаются
        with tenant.tenant_context(workspace.id):
            Appointment.objects.filter(pk=appointment.pk).update(
                start_at=start,
                end_at=start + timedelta(hours=1),
                blocked_from=start,
                blocked_to=start + timedelta(hours=1),
            )
            appointment = mark_attendance(
                Appointment.objects.get(pk=appointment.pk), came=True, payment_method="cash", actor_telegram_id=None
            )
            review = rate_visit(appointment, 2 if index == 0 else 5)
            if text:
                review = add_review_text(review, text)
            if index == 0:
                review.hidden_at = timezone.now()
                review.save(update_fields=["hidden_at"])
    assert len(texts) - 1 == PUBLIC_RATING_MIN_COUNT  # без скрытого как раз хватает для публичного рейтинга

    page = html(site.get(f"/{workspace.slug}"))
    assert "Отлично подстриг" in page and "Приду ещё" in page
    assert "Скрытый отзыв" not in page  # скрытое админом не показывается
    assert "Тимур ·" in page and "Каримов" not in page  # только имя клиента
    assert "<b>5,0</b>" in page  # скрытая двойка не влияет на рейтинг...
    assert "оценок: 5" in page  # ...и не считается


# --- Занятые адреса -------------------------------------------------------------------------


def test_reserved_slugs_cover_site_paths() -> None:
    assert {"app", "api", "static", "media", "health", "telegram"} <= RESERVED_SLUGS


def test_auto_slug_skips_reserved_names() -> None:
    user = TelegramUser.objects.create(telegram_id=9_100_001, first_name="Тест", username="app")
    assert generate_unique_slug(user) == "app_2"


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_landing_files_exist_and_page_fits_the_server_csp(site, lang) -> None:  # type: ignore[no-untyped-def]
    page = html(site.get(f"/?lang={lang}"))
    files = set(re.findall(r'(?:src|href)="/static/([^"?]+)', page))
    assert len(files) > 12
    assert [name for name in files if not finders.find(name)] == []
    assert f"night-{lang}.webp" in page
    # Nginx отдаёт сайт с CSP без 'unsafe-inline': стили и скрипты в разметке браузер бы отбросил.
    assert "style=" not in page and "<style" not in page and re.search(r"<script(?![^>]* src=)", page) is None


@pytest.mark.parametrize("theme", ["", *Theme.values])
def test_barber_page_follows_the_masters_theme(site, make_user, make_workspace, theme) -> None:  # type: ignore[no-untyped-def]
    workspace, _ = open_barber(make_user, make_workspace)
    code = PlanCode.MASTER_1 if theme in SALON_THEMES else PlanCode.TARIFF_1
    plan, _ = Plan.objects.get_or_create(code=code, defaults={"name": code})
    Workspace.objects.filter(pk=workspace.pk).update(theme=theme, plan=plan)
    assert f'data-theme="{theme or Theme.NIGHT}"' in html(site.get(f"/{workspace.slug}"))


def test_barber_page_shows_service_photo(site, make_user, make_workspace, settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    settings.MEDIA_ROOT = tmp_path
    workspace, service = open_barber(make_user, make_workspace)
    with tenant.tenant_context(workspace.id):
        service.photo.save("x.jpg", ContentFile(_jpeg_with_exif(64, 64)))
    assert f'<img src="{service.photo.url}"' in html(site.get(f"/{workspace.slug}"))


def test_templates_use_only_existing_texts() -> None:
    """Опечатка в {{ t.ключ }} не роняет Django, а молча оставляет пустое место; лишние ключи тоже ловим."""
    from apps.web import views
    from apps.web.texts import TEXTS

    root = Path(views.__file__).parent
    templates = "".join(path.read_text(encoding="utf-8") for path in root.glob("templates/web/*.html"))
    used = set(re.findall(r"\bt\.(\w+)", templates))
    code = Path(views.__file__).read_text(encoding="utf-8").replace("'", '"')
    assert used - TEXTS.keys() == set()
    built = ("sample_", "look_", "plan_", "connect_")  # ключи, которые views.py собирает по номеру или виду
    unused = {key for key in TEXTS.keys() - used if f'"{key}"' not in code and not key.startswith(built)}
    assert unused == set()
