"""Синхронный вызов Telegram Bot API для воркера (без aiogram: воркеру нужен один метод sendMessage).

Адрес запроса содержит токен бота, поэтому он никогда не попадает в логи и тексты ошибок.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Protocol

from django.conf import settings

API_BASE = "https://api.telegram.org"
TIMEOUT_SECONDS = 15


class TelegramTransport(Protocol):
    """Отправляет запрос в Bot API и возвращает его JSON-ответ ({"ok": ..., ...}).

    Сетевые сбои — исключение OSError. В тестах подменяется заглушкой.
    """

    def __call__(self, method: str, payload: dict[str, Any]) -> dict[str, Any]: ...


def http_transport(method: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    request = urllib.request.Request(  # noqa: S310 — адрес фиксированный, https
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            return json.loads(response.read())  # type: ignore[no-any-return]
    except urllib.error.HTTPError as error:
        # Telegram и на ошибки отвечает JSON-ом с error_code и description.
        body = error.read()
        try:
            return json.loads(body)  # type: ignore[no-any-return]
        except ValueError:
            return {"ok": False, "error_code": error.code, "description": f"HTTP {error.code}"}
