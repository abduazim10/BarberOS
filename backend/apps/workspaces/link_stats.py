"""Статистика ссылки (D55): сколько открыли, сколько поделились номером, сколько записались сами.

Один человек считается один раз в день по каждому виду. Человек — обезличенный ключ: HMAC от
Telegram id (бот, запись) или от IP и браузера (сайт). Сами id и IP не хранятся.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count
from django.http import HttpRequest
from django.utils import timezone

from .models import LinkEvent, LinkEventKind, Shop, Workspace

TASHKENT = ZoneInfo("Asia/Tashkent")


def visitor_key(source: str, value: object) -> str:
    raw = f"{source}:{value}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), raw, hashlib.sha256).hexdigest()[:32]


def web_visitor(request: HttpRequest) -> str | None:
    """Посетитель сайта; None — робот (превью ссылки в Telegram, поисковики): его не считаем."""
    agent = request.META.get("HTTP_USER_AGENT", "")
    if not agent or any(word in agent.lower() for word in ("bot", "spider", "crawl", "preview")):
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    return visitor_key("web", f"{forwarded or request.META.get('REMOTE_ADDR', '')}|{agent}")


def record(
    kind: LinkEventKind, visitor: str | None, *, workspace: Workspace | None = None, shop: Shop | None = None
) -> None:
    if visitor is None or (workspace is None and shop is None):
        return
    tz = ZoneInfo(workspace.timezone) if workspace is not None else TASHKENT
    day = timezone.now().astimezone(tz).date()
    # повтор того же человека в тот же день упирается в уникальный индекс и молча пропускается
    LinkEvent.objects.bulk_create(
        [LinkEvent(workspace=workspace, shop=shop, kind=kind, day=day, visitor=visitor)], ignore_conflicts=True
    )


def counts(
    first_day: date, last_day: date, *, workspace: Workspace | None = None, shop: Shop | None = None
) -> dict[str, Any]:
    rows = (
        LinkEvent.objects.filter(workspace=workspace, shop=shop, day__gte=first_day, day__lte=last_day)
        .values("kind")
        .annotate(n=Count("id"))
    )
    found = {row["kind"]: row["n"] for row in rows}
    return {kind.value: found.get(kind.value, 0) for kind in LinkEventKind}
