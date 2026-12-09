from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [enable_tenant_rls("catalog_service")]
