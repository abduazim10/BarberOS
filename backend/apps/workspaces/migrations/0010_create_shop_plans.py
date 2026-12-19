from django.db import migrations

PLANS = [
    ("SHOP_1", "Барбершоп", False),
    ("SHOP_2", "Барбершоп (с предоплатой)", True),
]


def create_plans(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Тарифы барбершопа (D46). Цены задаст админ."""
    from apps.core.ids import uuid7

    Plan = apps.get_model("workspaces", "Plan")
    for code, name, has_prepayment in PLANS:
        Plan.objects.get_or_create(code=code, defaults={"id": uuid7(), "name": name, "has_prepayment": has_prepayment})


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0009_shops")]

    operations = [migrations.RunPython(create_plans, migrations.RunPython.noop)]
