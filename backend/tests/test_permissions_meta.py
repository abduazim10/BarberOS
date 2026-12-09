"""Каждый endpoint обязан явно объявить права доступа — иначе тест падает.

Так новый endpoint не сможет «случайно» остаться с правами по умолчанию.
"""

from __future__ import annotations

from collections.abc import Iterator

from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.settings import api_settings
from rest_framework.views import APIView


def _iter_views(patterns: list, prefix: str = "") -> Iterator[tuple[str, type]]:
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from _iter_views(pattern.url_patterns, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            cls = getattr(pattern.callback, "cls", None)
            if cls is not None:
                yield prefix + str(pattern.pattern), cls


def test_every_api_view_declares_permissions() -> None:
    views = list(_iter_views(get_resolver().url_patterns))
    assert views, "не найдено ни одного endpoint"
    missing = [
        route
        for route, cls in views
        if issubclass(cls, APIView) and cls.permission_classes is api_settings.DEFAULT_PERMISSION_CLASSES
    ]
    assert not missing, f"Не объявлены permission_classes: {missing}"
