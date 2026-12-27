"""Ссылки на карты и такси до места барбера — для напоминаний, карточки записи и сайта.

И обратное: точка из ссылки Яндекс Карт, которую мастер вставил в профиле (D72)."""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import Decimal
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from apps.core.exceptions import DomainError

from .models import Workspace

# Публичный идентификатор приложения Яндекс Go для ссылок «построить маршрут на такси»
# (из документации Яндекс Go для партнёров): без него ссылка открывает только сайт.
YANDEX_GO_TRACKING_ID = "1178268795219780156"


def has_location(workspace: Workspace) -> bool:
    return workspace.latitude is not None and workspace.longitude is not None


def route_url(workspace: Workspace) -> str:
    """Яндекс Карты с точкой барбера: там можно построить маршрут пешком, на машине или автобусе."""
    point = f"{workspace.longitude},{workspace.latitude}"
    return "https://yandex.uz/maps/?" + urlencode(
        {"pt": point, "z": "17", "l": "map", "rtext": f"~{workspace.latitude},{workspace.longitude}"}
    )


def taxi_url(workspace: Workspace) -> str:
    """Яндекс Go с уже указанной точкой назначения; откуда ехать, клиент выберет сам."""
    params = {
        "end-lat": str(workspace.latitude),
        "end-lon": str(workspace.longitude),
        "appmetrica_tracking_id": YANDEX_GO_TRACKING_ID,
    }
    return "https://3.redirect.appmetrica.yandex.com/route?" + urlencode(params)


# --- Точка из ссылки Яндекс Карт (D72) ---------------------------------------------------

# Сервер сам открывает присланную ссылку, поэтому ходит только на Яндекс Карты —
# и по каждому перенаправлению проверяет адрес заново.
YANDEX_HOST = re.compile(r"(?:(?:www|maps)\.)?yandex\.(?:uz|ru|com|kz|by|kg|com\.tr)")
MAX_REDIRECTS = 4
FETCH_TIMEOUT_SECONDS = 5
MAX_PAGE_BYTES = 1_000_000

NUMBER = r"(-?\d{1,3}(?:\.\d+)?)"
PAIR = re.compile(rf"\s*{NUMBER}\s*,\s*{NUMBER}")
# Картинка-превью страницы: метка pt есть, только если Яндекс нашёл само место.
PAGE_PIN = re.compile(rf'property="og:image" content="[^"]*[?;&]pt={NUMBER}(?:%2C|,){NUMBER}')

# Страница заведения: адрес с точкой на ней один; на странице поиска их много — какой нужен, неизвестно.
PAGE_PLACE = re.compile(rf'"address":"[^"]*","coordinates":\[{NUMBER},{NUMBER}\]')

Point = tuple[Decimal, Decimal]  # широта, долгота
Fetch = Callable[[str], tuple[str, str]]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: object) -> None:  # type: ignore[override]
        return None


def _fetch(url: str) -> tuple[str, str]:
    """(адрес перенаправления, страница): одно из двух, при сбое — пусто."""
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})  # noqa: S310 — адрес проверен _is_yandex_maps
    try:
        with build_opener(_NoRedirect).open(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            return "", response.read(MAX_PAGE_BYTES).decode("utf-8", "replace")
    except HTTPError as error:
        with error:
            return error.headers.get("Location") or "", ""
    except (OSError, HTTPException):
        return "", ""


def point_from_link(text: str, fetch: Fetch = _fetch) -> Point:
    """Точка по ссылке из «Поделиться»: метка в адресе, место на странице, иначе — центр карты."""
    found = re.search(r"https?://\S+", text)
    url = _clean(found.group() if found else "https://" + text.strip())
    center: Point | None = None
    for _ in range(MAX_REDIRECTS):
        if not _is_yandex_maps(url):
            break
        query = parse_qs(urlsplit(url).query)
        if pin := _pin(query):
            return pin
        center = _lon_lat(query, "ll", "sll") or center
        location, page = fetch(url)
        places = PAGE_PIN.findall(page) or PAGE_PLACE.findall(page)
        if len(places) == 1 and (point := _point(places[0][1], places[0][0])):
            return point
        if not location:
            break
        url = _clean(urljoin(url, location))
    return center or _not_found()


def _not_found() -> Point:
    raise DomainError("bad_map_link", "Не нашли точку по этой ссылке")


def _clean(url: str) -> str:
    return quote(re.sub(r"^http://", "https://", url), safe="%/:=&?~#+!$,;'@()*[]")


def _is_yandex_maps(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or port or parts.username is not None or not YANDEX_HOST.fullmatch(host):
        return False
    return host.startswith("maps.") or parts.path == "/maps" or parts.path.startswith("/maps/")


def _pin(query: dict[str, list[str]]) -> Point | None:
    """Точное место в адресе: метка, «Что здесь», координаты в поиске, конец маршрута."""
    if pin := _lon_lat(query, "whatshere[point]", "poi[point]", "pt"):
        return pin
    text = PAIR.fullmatch(query.get("text", [""])[0].strip())
    route = PAIR.fullmatch(query.get("rtext", [""])[0].split("~")[-1])
    match = text or route
    return _point(match[1], match[2]) if match else None


def _lon_lat(query: dict[str, list[str]], *names: str) -> Point | None:
    """Яндекс пишет сначала долготу: pt=69.203,41.285."""
    for name in names:
        match = PAIR.match(query.get(name, [""])[0])
        if match and (point := _point(match[2], match[1])):
            return point
    return None


def _point(latitude: str, longitude: str) -> Point | None:
    lat, lon = (Decimal(value).quantize(Decimal("0.000001")) for value in (latitude, longitude))
    return (lat, lon) if abs(lat) <= 90 and abs(lon) <= 180 else None
