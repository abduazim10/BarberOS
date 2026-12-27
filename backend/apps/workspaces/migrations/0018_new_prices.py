from decimal import Decimal

from django.db import migrations

PRICES = {"TARIFF_1": 99_000, "MASTER_1": 99_000, "SHOP_1": 199_000, "SALON_1": 199_000}


def update_plans(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Новые цены (D73); кабинеты с предоплатой — на такой же тариф без неё (D74)."""
    Plan = apps.get_model("workspaces", "Plan")
    Workspace = apps.get_model("workspaces", "Workspace")
    for code, price in PRICES.items():
        Plan.objects.filter(code=code).update(price=Decimal(price))
    for code in ("TARIFF", "MASTER", "SHOP"):
        plan = Plan.objects.filter(code=f"{code}_1").first()
        if plan is not None:
            Workspace.objects.filter(plan__code=f"{code}_2").update(plan=plan)


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0017_salon_plans")]

    operations = [migrations.RunPython(update_plans, migrations.RunPython.noop)]
