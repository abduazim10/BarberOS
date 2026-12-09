"""python manage.py runbot            — локально (polling)
python manage.py runbot --webhook  — production (webhook за Nginx)"""

from __future__ import annotations

import asyncio
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.bot.telegram_app import run_polling, run_webhook


class Command(BaseCommand):
    help = "Запустить Telegram-бота BarberOS"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--webhook", action="store_true", help="Режим webhook (production)")
        parser.add_argument("--host", default="0.0.0.0", help="Адрес для webhook-сервера")  # noqa: S104
        parser.add_argument("--port", type=int, default=8081, help="Порт для webhook-сервера")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN не задан в .env")
        if options["webhook"]:
            run_webhook(options["host"], options["port"])
        else:
            asyncio.run(run_polling())
