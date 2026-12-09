from django.db import migrations

from apps.core.rls import allow_reading_rows_of_own_client_cards, enable_tenant_rls


class Migration(migrations.Migration):
    """Записи видны только своему барберу; клиент может читать свои записи у всех барберов."""

    dependencies = [("booking", "0001_initial")]

    operations = [
        enable_tenant_rls("booking_appointment"),
        allow_reading_rows_of_own_client_cards("booking_appointment"),
        enable_tenant_rls("booking_appointmentevent"),
    ]
