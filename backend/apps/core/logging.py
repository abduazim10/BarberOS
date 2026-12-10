"""JSON-логи с request_id, вычисткой секретов и маскированием телефонов.

Токен бота имеет вид `123456789:AA...`; он может попасть в лог через URL Bot API
(`https://api.telegram.org/bot<TOKEN>/...`). Такие фрагменты заменяются на `[REDACTED]`.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from .middleware import request_id_var

_SECRET_PATTERNS = [
    re.compile(r"bot\d{5,}:[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b\d{5,}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"(?i)(authorization:\s*bearer\s+)[A-Za-z0-9._~+/=-]+"),
]

# Телефоны в логах маскируются (раздел 8, п. 9): +998901234567 → +99890******67.
# Берём только номера с «+» или узбекским кодом 998, чтобы не трогать Telegram ID и суммы.
_PHONE_PATTERN = re.compile(r"(?<!\d)(\+?998\d{2}|\+\d{3,5})(\d{3,9})(\d{2})(?!\d)")


def redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            text = pattern.sub(lambda m: m.group(1) + "[REDACTED]", text)
        else:
            text = pattern.sub("[REDACTED]", text)
    return _PHONE_PATTERN.sub(lambda m: m.group(1) + "*" * len(m.group(2)) + m.group(3), text)


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class RedactSecretsFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def sentry_before_send(event: Any, hint: Any) -> Any:
    """Вычистить секреты из события Sentry перед отправкой."""
    return json.loads(redact(json.dumps(event, default=str)))
