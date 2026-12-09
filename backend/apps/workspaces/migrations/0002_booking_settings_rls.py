from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0001_initial")]

    operations = [enable_tenant_rls("workspaces_bookingsettings")]
