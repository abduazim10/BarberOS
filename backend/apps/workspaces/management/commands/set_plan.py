"""python manage.py set_plan <адрес барбера> <1|2> — сменить тариф.

Пока нет админ-панели (этап 9), тариф меняется этой командой. Тариф 2 включает предоплату.
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.audit.services import record_event
from apps.workspaces.models import Plan, PlanCode, Workspace

PLANS = {"1": PlanCode.TARIFF_1, "2": PlanCode.TARIFF_2}


class Command(BaseCommand):
    help = "Сменить тариф барбера (1 — без предоплаты, 2 — с предоплатой)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("slug", help="Адрес барбера, например demo_barber")
        parser.add_argument("plan", choices=sorted(PLANS), help="1 или 2")

    def handle(self, *args: Any, **options: Any) -> None:
        workspace = Workspace.objects.filter(slug__iexact=options["slug"]).first()
        if workspace is None:
            raise CommandError(f"Барбер {options['slug']} не найден")
        plan = Plan.objects.get(code=PLANS[options["plan"]])
        previous = workspace.plan.code if workspace.plan else None
        workspace.plan = plan
        workspace.save(update_fields=["plan", "updated_at"])
        record_event(
            action="workspace.plan_changed",
            actor_telegram_id=None,
            workspace_id=workspace.id,
            object_type="workspace",
            object_id=str(workspace.id),
            details={"before": previous, "after": plan.code, "via": "manage.py set_plan"},
        )
        self.stdout.write(f"{workspace.slug}: {plan.name}")
