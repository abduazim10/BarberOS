from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("schedule", "0001_initial")]

    operations = [
        enable_tenant_rls("schedule_workpattern"),
        enable_tenant_rls("schedule_timeoff"),
    ]
