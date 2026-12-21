from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("clients", "0004_broadcasts")]

    operations = [enable_tenant_rls("clients_broadcast")]
