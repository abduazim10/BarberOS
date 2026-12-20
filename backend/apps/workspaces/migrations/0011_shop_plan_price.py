from decimal import Decimal

from django.db import migrations


def set_price(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Цена тарифа «Барбершоп» — 350 000 сум в месяц (D52), если админ её ещё не задал."""
    Plan = apps.get_model("workspaces", "Plan")
    Plan.objects.filter(code="SHOP_1", price=0).update(price=Decimal(350000))


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0010_create_shop_plans")]

    operations = [migrations.RunPython(set_price, migrations.RunPython.noop)]
