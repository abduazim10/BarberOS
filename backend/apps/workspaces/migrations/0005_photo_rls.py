from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("workspaces", "0004_profile_and_photos")]

    operations = [enable_tenant_rls("workspaces_workspacephoto")]
