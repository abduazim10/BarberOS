"""Публичный сайт (этап 12, решение D44): главная BarberOS и страница мастера barberos.uz/<адрес>.

Страницы собирает сервер, а не JavaScript: превью ссылки в Instagram и Telegram (og:*)
видно сразу, а страница открывается даже во встроенном браузере Instagram без скриптов.
Показываем только то, что мастер и так показывает клиентам в боте.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, HttpResponsePermanentRedirect, HttpResponseRedirect
from django.shortcuts import render
from django.templatetags.static import static
from django.views import View

from apps.catalog.services import active_services
from apps.core import tenant
from apps.notifications.appointments import format_money
from apps.reviews.models import Review
from apps.reviews.services import public_rating
from apps.schedule.models import WorkPattern
from apps.workspaces import link_stats, shops
from apps.workspaces.links import has_location, route_url, taxi_url
from apps.workspaces.models import (
    SHOP_PLAN_CODES,
    LinkEventKind,
    Plan,
    Shop,
    Workspace,
    WorkspacePhoto,
    WorkspaceStatus,
    shop_by_slug,
    workspace_by_slug,
)

from .texts import TEXTS, WEEKDAYS, pick_language, texts_for

MINI_APP_PATH = "/app/"
STATIC_DIR = Path(__file__).resolve().parent / "static" / "web"
# Сколько последних отзывов с текстом показать на странице мастера.
PUBLIC_REVIEWS_LIMIT = 6


@lru_cache(maxsize=1)
def _cached_asset_version() -> str:
    return _asset_version()


def _asset_version() -> str:
    """Метка версии стилей и скрипта (?v=…): после обновления сайта браузеры сразу берут новые файлы,
    хотя Nginx разрешает кэшировать /static/ на сутки."""
    digest = hashlib.sha256()
    for name in ("site.css", "site.js"):
        digest.update((STATIC_DIR / name).read_bytes())
    return digest.hexdigest()[:10]


def _base_context(request: HttpRequest) -> dict[str, Any]:
    lang = pick_language(request.GET.get("lang"))
    contact = settings.ADMIN_CONTACT_USERNAME or settings.TELEGRAM_BOT_USERNAME
    return {
        "lang": lang,
        "other_lang": "uz" if lang == "ru" else "ru",
        "t": texts_for(lang),
        # В разработке файлы меняются на ходу — считаем метку заново на каждый запрос.
        "asset_version": _asset_version() if settings.DEBUG else _cached_asset_version(),
        "connect_url": f"https://t.me/{contact}" if contact else "",
        "canonical": request.build_absolute_uri(request.path),
        "og_image": request.build_absolute_uri(static("web/barberos-avatar-640.png")),
    }


class LandingView(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        if "mode" in request.GET:
            # Кнопки и меню, выданные ботом до D44, открывают корень домена: отправляем в Mini App.
            # Данные Telegram (#tgWebAppData) браузер переносит при перенаправлении сам.
            query = request.META.get("QUERY_STRING", "")
            return HttpResponseRedirect(f"{MINI_APP_PATH}?{query}")
        context = _base_context(request)
        lang = context["lang"]
        plans = [
            {
                "name": plan.name,
                "price": format_money(plan.price, lang) if plan.price > 0 else "",
                "has_prepayment": plan.has_prepayment,
                "is_shop": plan.code in SHOP_PLAN_CODES,
            }
            # Тариф с предоплатой пока не продаём — на сайте его нет (в админке остаётся).
            for plan in Plan.objects.filter(has_prepayment=False).order_by("price", "code")
        ]
        return render(request, "web/landing.html", {**context, "plans": plans, "weekdays": WEEKDAYS[lang][:5]})


class BarberPageView(View):
    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        context = _base_context(request)
        shop = shop_by_slug(slug)
        workspace = None if shop else workspace_by_slug(slug, status=WorkspaceStatus.ACTIVE)
        current = (shop or workspace).slug if (shop or workspace) else None  # type: ignore[union-attr]
        if current is not None and current.lower() != slug.lower():
            # прежний адрес (D54): постоянное перенаправление на новый, с тем же ?lang
            query = request.META.get("QUERY_STRING", "")
            return HttpResponsePermanentRedirect(f"/{current}" + (f"?{query}" if query else ""))
        if shop is None and workspace is None:
            return render(request, "web/not_found.html", context, status=404)
        link_stats.record(LinkEventKind.OPENED, link_stats.web_visitor(request), workspace=workspace, shop=shop)
        if shop is not None:
            return _shop_page(request, shop, context)
        if workspace is None:  # для mypy: выше уже проверено
            raise Http404
        lang = context["lang"]
        names = {"name": workspace.display_name}

        with tenant.tenant_context(workspace.id):
            photos = [photo.image.url for photo in WorkspacePhoto.objects.all()]
            services = [
                {
                    "name": service.name,
                    "description": service.description,
                    "price": format_money(service.price, lang),
                    "duration": service.duration_min,
                }
                for service in active_services().filter(is_active=True)
            ]
            days = {day.weekday: day for day in WorkPattern.objects.all()}
        rating = public_rating(workspace)
        reviews = _public_reviews(workspace) if rating else []
        bot = settings.TELEGRAM_BOT_USERNAME
        if not bot:
            raise Http404("Бот не настроен")
        start = f"b_{workspace.slug}"

        return render(
            request,
            "web/barber.html",
            {
                **context,
                "barber": workspace,
                "photos": photos,
                "services": services,
                "reviews": reviews,
                "schedule": _schedule(days, lang),
                "rating": {
                    "average": str(rating.average).replace(".", ","),
                    "count": rating.count,
                    "stars": round(rating.average or 0),
                }
                if rating and rating.average is not None
                else None,
                "bot": bot,
                "start": start,
                "book_url": f"https://t.me/{bot}?start={start}",
                "route_url": route_url(workspace) if has_location(workspace) else "",
                "taxi_url": taxi_url(workspace) if has_location(workspace) else "",
                "meta_title": TEXTS["barber_meta_title"][lang].format(**names),
                "meta_description": TEXTS["barber_meta_description"][lang].format(**names),
                "og_image": request.build_absolute_uri(photos[0]) if photos else context["og_image"],
                "rating_count": TEXTS["rating_count"][lang].format(n=rating.count) if rating else "",
            },
        )


def _shop_page(request: HttpRequest, shop: Shop, context: dict[str, Any]) -> HttpResponse:
    """barberos.uz/<адрес шопа> (3.16): мастера по свободному времени, у каждого «от X» (D48)."""
    if shops.shop_status(shop) != WorkspaceStatus.ACTIVE:
        return render(request, "web/not_found.html", context, status=404)
    bot = settings.TELEGRAM_BOT_USERNAME
    if not bot:
        raise Http404("Бот не настроен")
    lang = context["lang"]
    cards = shops.barber_cards(shop)
    names = {"name": shop.display_name}
    start = f"{shops.SHOP_PAYLOAD_PREFIX}{shop.slug}"
    cover = next((card.photo for card in cards if card.photo), "")
    from_price = min((card.from_price for card in cards), default=None)
    return render(
        request,
        "web/shop.html",
        {
            **context,
            "shop": shop,
            "cover": cover,
            "from_price": TEXTS["price_from"][lang].format(value=format_money(from_price, lang)) if from_price else "",
            "barbers": [
                {
                    "slug": card.workspace.slug,
                    "name": card.workspace.display_name,
                    "photo": card.photo,
                    "from_price": TEXTS["price_from"][lang].format(value=format_money(card.from_price, lang)),
                    "rating": str(card.rating.average).replace(".", ",") if card.rating and card.rating.average else "",
                }
                for card in cards
            ],
            "bot": bot,
            "start": start,
            "book_url": f"https://t.me/{bot}?start={start}",
            "meta_title": TEXTS["shop_meta_title"][lang].format(**names),
            "meta_description": TEXTS["shop_meta_description"][lang].format(**names),
            "og_image": request.build_absolute_uri(cover) if cover else context["og_image"],
        },
    )


def _public_reviews(workspace: Workspace) -> list[dict[str, Any]]:
    """Последние нескрытые отзывы с текстом (раздел 3.14). Клиент — только по имени, без фамилии."""
    tz = ZoneInfo(workspace.timezone)
    with tenant.tenant_context(workspace.id):
        reviews = (
            Review.objects.filter(hidden_at__isnull=True)
            .exclude(text="")
            .select_related("client")
            .order_by("-created_at")[:PUBLIC_REVIEWS_LIMIT]
        )
        return [
            {
                "rating": review.rating,
                "text": review.text,
                "name": (review.client.name.split() or [""])[0],
                "date": review.created_at.astimezone(tz).strftime("%d.%m.%Y"),
            }
            for review in reviews
        ]


def _schedule(days: dict[int, WorkPattern], lang: str) -> list[dict[str, str]]:
    """«Пн 10:00–20:00, перерыв 13:00–14:00» по дням недели; без рабочих часов — выходной."""
    rows = []
    for weekday, name in enumerate(WEEKDAYS[lang]):
        day = days.get(weekday)
        if day is None:
            rows.append({"day": name, "hours": TEXTS["day_off"][lang], "off": "1"})
            continue
        hours = f"{day.start_time:%H:%M}–{day.end_time:%H:%M}"
        if day.break_start and day.break_end:
            hours += f", {TEXTS['break'][lang]} {day.break_start:%H:%M}–{day.break_end:%H:%M}"
        rows.append({"day": name, "hours": hours, "off": ""})
    return rows
