"""python manage.py runworker — разбирает очередь уведомлений (решение D20).

Бесконечный цикл: отправить всё, чему пришло время; если отправлять нечего — подождать
пару секунд. Можно запустить несколько копий: строки блокируются (SKIP LOCKED), дублей не будет.
Напоминания и вопрос «Клиент пришёл?» — это те же строки очереди с отложенным send_after.

Раз в 30 секунд воркер ещё и снимает просроченные брони предоплаты (раздел 3.5, п. 7),
а раз в 10 минут — задачи подписок: напоминания барберам, очередь на удаление, сводка админу.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import close_old_connections

from apps.adminpanel.jobs import run_subscription_jobs
from apps.booking.payments import expire_holds
from apps.notifications.sender import send_due

logger = logging.getLogger(__name__)

EXPIRE_HOLDS_EVERY_SECONDS = 30
SUBSCRIPTION_JOBS_EVERY_SECONDS = 600


class Command(BaseCommand):
    help = "Отправлять уведомления и напоминания из очереди"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--poll-seconds", type=float, default=2.0, help="Пауза, когда очередь пуста")
        parser.add_argument("--once", action="store_true", help="Один проход и выход (для отладки)")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN не задан в .env")
        logger.info("Воркер уведомлений запущен")
        next_expiry_check = 0.0
        next_subscription_jobs = 0.0
        while True:
            close_old_connections()  # не держать «умершее» подключение к БД между проходами
            if time.monotonic() >= next_expiry_check:
                next_expiry_check = time.monotonic() + EXPIRE_HOLDS_EVERY_SECONDS
                try:
                    if expired := expire_holds():
                        logger.info("Снято просроченных броней: %s", expired)
                except Exception:
                    logger.exception("Сбой при снятии просроченных броней")
            if time.monotonic() >= next_subscription_jobs:
                next_subscription_jobs = time.monotonic() + SUBSCRIPTION_JOBS_EVERY_SECONDS
                try:
                    if done := {name: count for name, count in run_subscription_jobs().items() if count}:
                        logger.info("Задачи подписок: %s", done)
                except Exception:
                    logger.exception("Сбой в задачах подписок")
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
