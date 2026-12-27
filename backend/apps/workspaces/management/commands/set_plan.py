"""python manage.py set_plan <адрес мастера> <код тарифа> — сменить тариф без админ-панели."""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.audit.services import record_event
from apps.workspaces.models import Plan, PlanCode, Workspace


class Command(BaseCommand):
    help = "Сменить тариф мастера: TARIFF_1 — барбер, MASTER_1 — мастер, …_2 — с предоплатой"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("slug", help="Адрес барбера, например demo_barber")
        parser.add_argument("plan", choices=PlanCode.values, help="Код тарифа")

    def handle(self, *args: Any, **options: Any) -> None:
        workspace = Workspace.objects.filter(slug__iexact=options["slug"]).first()
        if workspace is None:
            raise CommandError(f"Барбер {options['slug']} не найден")
        plan = Plan.objects.get(code=options["plan"])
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
