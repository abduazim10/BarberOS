"""python manage.py dev_init_data <telegram_id> — подписанный initData для отладки Mini App
в обычном браузере (без Telegram). Работает ТОЛЬКО при DJANGO_DEBUG=true.

Как пользоваться: открыть адрес Mini App с хэшем
    http://localhost:5173/?mode=client&barber=<slug>#tgWebAppData=<вывод команды>
Скрипт telegram-web-app.js сам прочитает initData из хэша, как это делает Telegram.
"""

from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import quote

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.identity.init_data import sign_init_data


class Command(BaseCommand):
    help = "Подписанный initData для отладки Mini App в браузере (только DEBUG)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("telegram_id", type=int)
        parser.add_argument("--first-name", default="Тест")
        parser.add_argument("--language", default="ru")
        # Вход перезаписывает имя и username в базе — для настоящего аккаунта передайте его данные.
        parser.add_argument("--username", default="")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Команда доступна только в режиме отладки (DJANGO_DEBUG=true)")
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN не задан")
        user = {"id": options["telegram_id"], "first_name": options["first_name"], "language_code": options["language"]}
        if options["username"]:
            user["username"] = options["username"]
        fields = {
            "auth_date": str(int(time.time())),
            "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
        }
        init_data = sign_init_data(fields, settings.TELEGRAM_BOT_TOKEN)
        # В хэше адреса значение должно быть закодировано целиком.
        self.stdout.write(quote(init_data, safe=""))
