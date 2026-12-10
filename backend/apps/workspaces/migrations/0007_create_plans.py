from django.db import migrations

PLANS = [
    ("TARIFF_1", "Тариф 1", False),
    ("TARIFF_2", "Тариф 2 (с предоплатой)", True),
]


def create_plans(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Два тарифа (раздел 1.4). Цены задаст админ; уже созданным кабинетам — тариф 1 (D24)."""
    from apps.core.ids import uuid7

    Plan = apps.get_model("workspaces", "Plan")
    Workspace = apps.get_model("workspaces", "Workspace")
    for code, name, has_prepayment in PLANS:
        Plan.objects.get_or_create(code=code, defaults={"id": uuid7(), "name": name, "has_prepayment": has_prepayment})
    Workspace.objects.filter(plan__isnull=True).update(plan=Plan.objects.get(code="TARIFF_1"))


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0006_plans_and_card")]

    operations = [migrations.RunPython(create_plans, migrations.RunPython.noop)]
