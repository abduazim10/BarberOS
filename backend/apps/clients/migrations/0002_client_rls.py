from django.db import migrations

from apps.core.rls import allow_reading_own_rows, enable_tenant_rls


class Migration(migrations.Migration):
    """Изоляция карточек клиентов: барбер видит только свои; клиент может читать
    свои карточки у всех барберов (нужно для выбора «к кому записаться»)."""

    dependencies = [("clients", "0001_initial")]

    operations = [
        enable_tenant_rls("clients_client"),
        allow_reading_own_rows("clients_client"),
    ]
