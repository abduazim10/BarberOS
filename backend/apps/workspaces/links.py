"""Ссылки на карты и такси до места барбера — для напоминаний, карточки записи и сайта."""

from __future__ import annotations

from urllib.parse import urlencode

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
