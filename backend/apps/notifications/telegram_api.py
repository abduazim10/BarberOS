"""Синхронный вызов Telegram Bot API для воркера (без aiogram: воркеру нужно несколько простых методов).

Адрес запроса содержит токен бота, поэтому он никогда не попадает в логи и тексты ошибок.
"""

from __future__ import annotations

import json
import secrets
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


# Файл в payload: (имя файла, содержимое, MIME-тип). Такой запрос уходит как multipart/form-data.
FileField = tuple[str, bytes, str]


def http_transport(method: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    if any(isinstance(value, tuple) for value in payload.values()):
        body, content_type = _multipart(payload)
    else:
        body, content_type = json.dumps(payload).encode(), "application/json"
    request = urllib.request.Request(  # noqa: S310 — адрес фиксированный, https
        url,
        data=body,
        headers={"Content-Type": content_type},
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


def _multipart(payload: dict[str, Any]) -> tuple[bytes, str]:
    """Запрос с файлом (например, картинка карточки записи). Вложенные поля — строкой JSON."""
    boundary = f"barberos{secrets.token_hex(12)}"
    parts: list[bytes] = []
    for name, value in payload.items():
        if isinstance(value, tuple):
            filename, data, mime = value
            header = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                f"Content-Type: {mime}\r\n\r\n"
            )
            parts.append(header.encode() + data + b"\r\n")
            continue
        text = json.dumps(value) if isinstance(value, dict | list | bool) else str(value)
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{text}\r\n'.encode())
    return b"".join(parts) + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def send_document(
    chat_id: int, filename: str, data: bytes, caption: str = "", transport: TelegramTransport | None = None
) -> dict[str, Any]:
    """Отправить файл (например, экспорт в Excel) как вложение. Файл передаётся из памяти.

    transport — для тестов; по умолчанию запрос multipart/form-data в Bot API.
    """
    if transport is not None:
        return transport(
            "sendDocument", {"chat_id": chat_id, "filename": filename, "size": len(data), "caption": caption}
        )
    boundary = f"barberos{secrets.token_hex(12)}"
    parts: list[bytes] = []
    for name, value in (("chat_id", str(chat_id)), ("caption", caption)):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{filename}"\r\n'
        "Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n".encode()
    )
    body = b"".join(parts) + data + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(  # noqa: S310 — адрес фиксированный, https
        f"{API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/sendDocument",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            return json.loads(response.read())  # type: ignore[no-any-return]
    except urllib.error.HTTPError as error:
        try:
            return json.loads(error.read())  # type: ignore[no-any-return]
        except ValueError:
            return {"ok": False, "error_code": error.code}
    except OSError:
        return {"ok": False, "error_code": 0, "description": "network"}
