"""Точка из ссылки Яндекс Карт (D72): что понимаем и куда сервер не ходит."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.core.exceptions import DomainError
from apps.workspaces import links
from apps.workspaces.links import point_from_link

POINT = (Decimal("41.285000"), Decimal("69.203000"))


def offline(url: str) -> tuple[str, str]:
    raise AssertionError(f"лишний запрос: {url}")


@pytest.mark.parametrize(
    "link",
    [
        "https://yandex.uz/maps/?pt=69.203,41.285&z=17&l=map",
        "https://yandex.ru/maps/10335/tashkent/?ll=69.1%2C41.1&whatshere%5Bpoint%5D=69.203%2C41.285&whatshere%5Bzoom%5D=17",
        "https://yandex.uz/maps/?ll=69.1,41.1&mode=poi&poi%5Bpoint%5D=69.203%2C41.285",
        "https://yandex.com/maps/?text=41.285%2C%2069.203",
        "http://maps.yandex.ru/?rtext=~41.285,69.203",
        "Мой салон, Чиланзар https://yandex.uz/maps/?pt=69.203,41.285",
        "yandex.uz/maps/?pt=69.203,41.285",
    ],
)
def test_pin_in_the_link_needs_no_request(link: str) -> None:
    assert point_from_link(link, offline) == POINT


def test_short_link_follows_redirect_and_reads_the_place_page() -> None:
    pages = {
        "https://yandex.uz/maps/-/CCUzYXu7xC": ("/maps/?ol=geo&text=Чиланзар&sll=69.1%2C41.1", ""),
        "https://yandex.uz/maps/?ol=geo&text=%D0%A7%D0%B8%D0%BB%D0%B0%D0%BD%D0%B7%D0%B0%D1%80&sll=69.1%2C41.1": (
            "",
            '<meta property="og:image" content="https://static-maps.yandex.ru/1.x/?ll=69.1%2C41.1&amp;pt=69.203%2C41.285%2Cplacemark">',
        ),
    }
    assert point_from_link("https://yandex.uz/maps/-/CCUzYXu7xC", pages.__getitem__) == POINT


def test_business_page_with_one_address_but_not_a_search_list() -> None:
    place = '"address":"Чиланзар, 9","coordinates":[69.203,41.285]'
    link = "https://yandex.uz/maps/org/salon/123/?ll=69.1%2C41.1&z=15"
    assert point_from_link(link, lambda url: ("", place)) == POINT
    with pytest.raises(DomainError):
        point_from_link("https://yandex.uz/maps/10335/tashkent/search/salon/", lambda url: ("", place + place))


def test_map_center_is_used_when_the_page_has_no_pin() -> None:
    link = "https://yandex.uz/maps/org/salon/123/?ll=69.203%2C41.285&z=17"
    assert point_from_link(link, lambda url: ("", "<html>")) == POINT


@pytest.mark.parametrize(
    "link",
    [
        "",
        "привет",
        "https://yandex.uz/search/?text=салон",
        "http://127.0.0.1:8000/maps/",
        "http://169.254.169.254/maps/?pt=69.203,41.285",
        "https://yandex.uz.evil.com/maps/",
        "https://evil.com/yandex.uz/maps/",
        "https://yandex.uz@evil.com/maps/",
        "https://yandex.uz:8000/maps/",
        "file:///maps/etc/passwd",
        "https://[bad/maps/",
    ],
)
def test_other_addresses_are_refused_without_a_request(link: str) -> None:
    with pytest.raises(DomainError) as error:
        point_from_link(link, offline)
    assert error.value.error_code == "bad_map_link"


def test_redirect_away_from_yandex_and_loops_stop() -> None:
    seen: list[str] = []

    def away(url: str) -> tuple[str, str]:
        seen.append(url)
        return "http://127.0.0.1:8000/maps/", ""

    with pytest.raises(DomainError):
        point_from_link("https://yandex.uz/maps/-/abc", away)
    assert seen == ["https://yandex.uz/maps/-/abc"]
    seen.clear()

    def loop(url: str) -> tuple[str, str]:
        seen.append(url)
        return url, ""

    with pytest.raises(DomainError):
        point_from_link("https://yandex.uz/maps/-/abc", loop)
    assert len(seen) == links.MAX_REDIRECTS


@pytest.mark.django_db
def test_map_point_endpoint(make_user, make_workspace, login) -> None:  # type: ignore[no-untyped-def]
    owner = make_user()
    make_workspace(owner)
    api = login(owner.telegram_id)
    found = api.post("/api/v1/barber/map-point", {"link": "https://yandex.uz/maps/?pt=69.203,41.285"}, format="json")
    assert found.json() == {"latitude": "41.285000", "longitude": "69.203000"}
    assert api.patch("/api/v1/barber/profile", found.json(), format="json").status_code == 200
    bad = api.post("/api/v1/barber/map-point", {"link": "https://evil.com/"}, format="json")
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "bad_map_link"
