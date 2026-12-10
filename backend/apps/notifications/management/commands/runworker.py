"""python manage.py runworker — разбирает очередь уведомлений (решение D20).

Бесконечный цикл: отправить всё, чему пришло время; если отправлять нечего — подождать
пару секунд. Можно запустить несколько копий: строки блокируются (SKIP LOCKED), дублей не будет.
Напоминания и вопрос «Клиент пришёл?» — это те же строки очереди с отложенным send_after.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import close_old_connections

from apps.notifications.sender import send_due

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Отправлять уведомления и напоминания из очереди"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--poll-seconds", type=float, default=2.0, help="Пауза, когда очередь пуста")
        parser.add_argument("--once", action="store_true", help="Один проход и выход (для отладки)")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN не задан в .env")
        logger.info("Воркер уведомлений запущен")
        while True:
            close_old_connections()  # не держать «умершее» подключение к БД между проходами
            try:
                result = send_due()
            except Exception:
                # Ошибка одного прохода не должна останавливать воркер.
                logger.exception("Сбой при отправке очереди")
                result = None
            if result and result.handled:
                logger.info(
                    "Очередь: отправлено %s, повтор %s, не доставлено %s, снято %s",
                    result.sent,
                    result.retried,
                    result.failed,
                    result.cancelled,
                )
            if options["once"]:
                return
            if not result or not result.handled:
                time.sleep(options["poll_seconds"])
