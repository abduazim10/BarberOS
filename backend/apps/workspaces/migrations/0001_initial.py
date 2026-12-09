import django.core.validators
import django.db.models.deletion
import django.db.models.functions.text
from django.db import migrations, models

import apps.core.ids


class Migration(migrations.Migration):
    initial = True

    dependencies = [("identity", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Workspace",
            fields=[
                ("id", models.UUIDField(default=apps.core.ids.uuid7, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "slug",
                    models.CharField(
                        max_length=32,
                        validators=[
                            django.core.validators.RegexValidator(
                                "^[a-z0-9][a-z0-9_]{2,31}$", "Только латиница, цифры и _, от 3 до 32 символов"
                            )
                        ],
                    ),
                ),
                ("display_name", models.CharField(max_length=128)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending_activation", "Ожидает активации"),
                            ("active", "Активен"),
                            ("stopped", "Остановлен"),
                            ("pending_deletion", "Ожидает удаления"),
                        ],
                        default="pending_activation",
                        max_length=24,
                    ),
                ),
                ("timezone", models.CharField(default="Asia/Tashkent", max_length=64)),
                ("currency", models.CharField(default="UZS", max_length=3)),
                ("active_until", models.DateTimeField(blank=True, null=True)),
                ("stopped_at", models.DateTimeField(blank=True, null=True)),
                (
                    "owner",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="workspace",
                        to="identity.telegramuser",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        django.db.models.functions.text.Lower("slug"), name="workspace_slug_unique_ci"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("slug__regex", "^[a-z0-9][a-z0-9_]{2,31}$")),
                        name="workspace_slug_format",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="BookingSettings",
            fields=[
                ("id", models.UUIDField(default=apps.core.ids.uuid7, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("slot_step_min", models.PositiveSmallIntegerField(default=15)),
                ("min_lead_min", models.PositiveIntegerField(default=60)),
                ("max_advance_days", models.PositiveSmallIntegerField(default=30)),
                (
                    "workspace",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="workspaces.workspace",
                    ),
                ),
            ],
            options={
                "abstract": False,
                "base_manager_name": "all_tenants",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("slot_step_min__gte", 5), ("slot_step_min__lte", 120)),
                        name="booking_slot_step_range",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("min_lead_min__lte", 10080)), name="booking_min_lead_range"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("max_advance_days__gte", 1), ("max_advance_days__lte", 365)),
                        name="booking_advance_range",
                    ),
                ],
            },
            managers=[
                ("objects", models.Manager()),
                ("all_tenants", models.Manager()),
            ],
        ),
    ]
