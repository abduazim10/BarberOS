"""Единый формат ошибок API:

{"error": {"code": "validation_error", "message": "...", "fields": {...}}}
"""

from __future__ import annotations

from typing import Any

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import set_rollback


class DomainError(exceptions.APIException):
    """Ошибка бизнес-правила с машинным кодом."""

    status_code: int = status.HTTP_400_BAD_REQUEST

    def __init__(
        self, code: str, message: str, http_status: int | None = None, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(detail=message, code=code)
        self.error_code = code
        # Дополнительные данные для клиента, например список мешающих записей.
        self.details = details
        if http_status is not None:
            self.status_code = http_status


def _code_of(exc: exceptions.APIException) -> str:
    if isinstance(exc, DomainError):
        return exc.error_code
    if isinstance(exc, exceptions.ValidationError):
        return "validation_error"
    return str(getattr(exc, "default_code", "error"))


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    if not isinstance(exc, exceptions.APIException):
        return None  # 500: Django залогирует, Sentry поймает

    body: dict[str, Any] = {"code": _code_of(exc)}
    if isinstance(exc, exceptions.ValidationError):
        body["message"] = "Проверьте введённые данные"
        body["fields"] = exc.detail
    else:
        body["message"] = str(exc.detail)
    if isinstance(exc, DomainError) and exc.details:
        body["details"] = exc.details

    headers: dict[str, str] = {}
    if auth_header := getattr(exc, "auth_header", None):
        headers["WWW-Authenticate"] = auth_header
    if wait := getattr(exc, "wait", None):
        headers["Retry-After"] = str(int(wait))

    set_rollback()
    return Response({"error": body}, status=exc.status_code, headers=headers)
