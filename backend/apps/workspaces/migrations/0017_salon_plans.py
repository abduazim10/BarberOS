from django.db import migrations, models

# Новый тариф: код, название, предоплата, с какого тарифа взять цену.
NEW_PLANS = [
    ("MASTER_1", "Мастер", False, "TARIFF_1"),
    ("MASTER_2", "Мастер с предоплатой", True, "TARIFF_2"),
    ("SALON_1", "Салон", False, "SHOP_1"),
]
NEW_NAMES = {
    "TARIFF_1": "Барбер",
    "TARIFF_2": "Барбер с предоплатой",
    "SHOP_2": "Барбершоп с предоплатой",
}


def add_plans(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Отдельные тарифы для салонов и мастеров (D71). Цены — как у барберских, админ поменяет сам."""
    from apps.core.ids import uuid7

    Plan = apps.get_model("workspaces", "Plan")
    for code, name in NEW_NAMES.items():
        Plan.objects.filter(code=code).update(name=name)
    prices = dict(Plan.objects.values_list("code", "price"))
    for code, name, has_prepayment, twin in NEW_PLANS:
        Plan.objects.get_or_create(
            code=code,
            defaults={"id": uuid7(), "name": name, "has_prepayment": has_prepayment, "price": prices.get(twin, 0)},
        )


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0016_shop_photo_workspace_theme")]

    operations = [
        migrations.AlterField(
            model_name="plan",
            name="code",
            field=models.CharField(
                choices=[
                    ("TARIFF_1", "Барбер"),
                    ("TARIFF_2", "Барбер с предоплатой"),
                    ("MASTER_1", "Мастер"),
                    ("MASTER_2", "Мастер с предоплатой"),
                    ("SHOP_1", "Барбершоп"),
                    ("SHOP_2", "Барбершоп с предоплатой"),
                    ("SALON_1", "Салон"),
                ],
                max_length=16,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="invite",
            name="kind",
            field=models.CharField(
                choices=[
                    ("barber", "Барбер"),
                    ("master", "Мастер"),
                    ("shop", "Барбершоп"),
                    ("salon", "Салон"),
                ],
                default="barber",
                max_length=16,
            ),
        ),
        migrations.RunPython(add_plans, migrations.RunPython.noop),
    ]
