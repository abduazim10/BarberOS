from __future__ import annotations

import logging

from django.conf import settings
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class LiveView(APIView):
    """Процесс жив (для перезапуска контейнера)."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class ReadyView(APIView):
    """Готов принимать трафик: доступны БД и Redis."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        checks: dict[str, str] = {}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = "ok"
        except Exception:
            logger.exception("Проверка БД не прошла")
            checks["database"] = "fail"

        if settings.REDIS_URL:
            try:
                from django.core.cache import cache

                cache.set("health:ping", "1", timeout=5)
                checks["redis"] = "ok" if cache.get("health:ping") == "1" else "fail"
            except Exception:
                logger.exception("Проверка Redis не прошла")
                checks["redis"] = "fail"

        healthy = all(value == "ok" for value in checks.values())
        return Response({"status": "ok" if healthy else "fail", "checks": checks}, status=200 if healthy else 503)
