"""python manage.py seed_demo — демо-данные для разработки (только DJANGO_DEBUG=true).

Создаёт (повторный запуск ничего не дублирует):
- барбера «Демо Барбер» (Telegram ID 100000001), адрес ссылки demo_barber, статус «активен»;
- график Пн–Сб 10:00–20:00 с перерывом 13:00–14:00 и четыре услуги;
- клиента (Telegram ID 100000002) с подтверждённым телефоном.
"""

from __future__ import annotations

from datetime import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Service
from apps.core import tenant
from apps.identity.models import TelegramUser
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Workspace, WorkspaceStatus
from apps.workspaces.services import create_workspace

BARBER_TELEGRAM_ID = 100000001
CLIENT_TELEGRAM_ID = 100000002
SLUG = "demo_barber"
SERVICES = [
    ("Стрижка", "Стрижка машинкой и ножницами, мытьё головы, укладка", 120000, 60),
    ("Стрижка + борода", "Стрижка и оформление бороды, горячее полотенце", 170000, 90),
    ("Оформление бороды", "Форма, контур опасной бритвой, уход", 70000, 30),
    ("Детская стрижка", "Для детей до 12 лет", 90000, 45),
]


class Command(BaseCommand):
    help = "Демо-данные для разработки Mini App (только DEBUG)"

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Только в режиме отладки (DJANGO_DEBUG=true)")
        now = timezone.now()
        barber, _ = TelegramUser.objects.get_or_create(
            telegram_id=BARBER_TELEGRAM_ID,
            defaults={
                "first_name": "Демо",
                "phone": "+998900000001",
                "phone_verified_at": now,
                "language_chosen_at": now,
            },
        )
        TelegramUser.objects.get_or_create(
            telegram_id=CLIENT_TELEGRAM_ID,
            defaults={
                "first_name": "Тимур",
                "phone": "+998900000002",
                "phone_verified_at": now,
                "language_chosen_at": now,
            },
        )
        workspace = Workspace.objects.filter(owner=barber).first() or create_workspace(barber, SLUG, "Демо Барбер")
        Workspace.objects.filter(pk=workspace.pk).update(
            status=WorkspaceStatus.ACTIVE,
            description="Барбер · классические и современные стрижки, борода",
            address="Ташкент, Чиланзар, 9-й квартал",
            place_description="Студия на первом этаже, вход со двора. Есть парковка.",
            latitude="41.285000",
            longitude="69.203000",
        )
        with tenant.tenant_context(workspace.id):
            if not WorkPattern.objects.exists():
                for weekday in range(6):
                    WorkPattern.objects.create(
                        weekday=weekday,
                        start_time=time(10),
                        end_time=time(20),
                        break_start=time(13),
                        break_end=time(14),
                    )
            if not Service.objects.exists():
                for order, (name, description, price, minutes) in enumerate(SERVICES):
                    Service.objects.create(
                        name=name, description=description, price=price, duration_min=minutes, sort_order=order
                    )
        self.stdout.write(f"Готово: барбер {SLUG} (Telegram ID {BARBER_TELEGRAM_ID}), клиент {CLIENT_TELEGRAM_ID}")
