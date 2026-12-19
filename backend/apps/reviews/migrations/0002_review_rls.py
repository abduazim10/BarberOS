from django.db import migrations

from apps.core.rls import allow_reading_rows_of_own_client_cards, enable_tenant_rls


class Migration(migrations.Migration):
    dependencies = [("reviews", "0001_initial"), ("clients", "0002_client_rls")]

    operations = [
        enable_tenant_rls("reviews_review"),
        # Клиент находит свой отзыв (чтобы дописать текст), не зная, у какого он барбера.
        allow_reading_rows_of_own_client_cards("reviews_review"),
    ]
