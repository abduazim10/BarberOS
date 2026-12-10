from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("finance", "0003_expense")]

    operations = [enable_tenant_rls("finance_expense")]
