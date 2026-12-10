"""python manage.py loadtest_data --create | --delete — данные для нагрузочного теста (раздел 10).

Создаёт активного барбера loadtest_barber (Пн–Вс 08:00–22:00, 3 услуги) и N тестовых клиентов
с подтверждёнными телефонами. Telegram ID тестовых людей помечены «бот заблокирован» — воркер
не отправит им ни одного сообщения, даже если такой ID случайно принадлежит живому человеку.

После теста: --delete удаляет барбера со всеми данными и тестовых людей.
На боевом сервере команда требует --confirm, чтобы её нельзя было запустить случайно.
"""

from __future__ import annotations

from datetime import time, timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.adminpanel.deletion import delete_workspace_data
from apps.catalog.models import Service
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Workspace, WorkspaceStatus
from apps.workspaces.services import create_workspace

SLUG = "loadtest_barber"
FIRST_ID = 990_000_000_001  # тестовые Telegram ID; сообщения им всё равно не уходят (см. выше)


class Command(BaseCommand):
    help = "Создать или удалить данные для нагрузочного теста"

    def add_arguments(self, parser: CommandParser) -> None:
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--create", action="store_true")
        group.add_argument("--delete", action="store_true")
        parser.add_argument("--clients", type=int, default=50, help="Сколько тестовых клиентов создать")
        parser.add_argument("--confirm", action="store_true", help="Разрешить запуск на боевом сервере")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not options["confirm"]:
            raise CommandError("На боевом сервере добавьте --confirm: команда создаёт и удаляет тестовые данные")
        if options["create"]:
            self._create(options["clients"])
        else:
            self._delete()

    @transaction.atomic
    def _create(self, clients: int) -> None:
        if Workspace.objects.filter(slug=SLUG).exists():
            raise CommandError("Данные уже есть — сначала --delete")
        blocked = timezone.now()  # «бот заблокирован»: сообщения этим людям не отправляются
        owner = TelegramUser.objects.create(
            telegram_id=FIRST_ID,
            first_name="Нагрузка",
            bot_blocked_at=blocked,
            phone="+998000000000",
            phone_verified_at=blocked,
        )
        workspace = create_workspace(owner, SLUG, "Нагрузочный тест")
        Workspace.objects.filter(pk=workspace.pk).update(
            status=WorkspaceStatus.ACTIVE, active_until=timezone.now() + timedelta(days=30)
        )
        with tenant.tenant_context(workspace.id):
            for weekday in range(7):
                WorkPattern.objects.create(weekday=weekday, start_time=time(8), end_time=time(22))
            for name, minutes in (("Стрижка", 30), ("Борода", 15), ("Комплекс", 60)):
                Service.objects.create(name=name, price=100000, duration_min=minutes)
        TelegramUser.objects.bulk_create(
            TelegramUser(
                telegram_id=FIRST_ID + index,
                first_name=f"Клиент {index}",
                phone=f"+998000{index:06d}",
                phone_verified_at=blocked,
                bot_blocked_at=blocked,
                language_chosen_at=blocked,
            )
            for index in range(1, clients + 1)
        )
        self.stdout.write(f"Готово: барбер {SLUG}, клиентов {clients}, Telegram ID с {FIRST_ID}")

    @transaction.atomic
    def _delete(self) -> None:
        workspace = Workspace.objects.filter(slug=SLUG).first()
        if workspace is not None:
            delete_workspace_data(workspace)
        deleted, _ = TelegramUser.objects.filter(
            telegram_id__gte=FIRST_ID, telegram_id__lt=FIRST_ID + 1_000_000
        ).delete()
        self.stdout.write(f"Удалено: барбер {SLUG}, тестовых людей и связанных строк {deleted}")
