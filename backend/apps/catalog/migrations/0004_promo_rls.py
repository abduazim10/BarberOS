from django.db import migrations

from apps.core.rls import enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("catalog", "0003_promos")]

    operations = [enable_tenant_rls("catalog_promo")]
