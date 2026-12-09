from django.contrib.postgres.operations import BtreeGistExtension, CITextExtension, TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Расширения PostgreSQL для следующих этапов:
    btree_gist — запрет пересекающихся записей (exclusion constraint),
    pg_trgm — поиск клиентов, citext — регистронезависимые slug.
    Все три — trusted extensions (PG13+), их может создать владелец БД."""

    initial = True
    dependencies: list = []

    operations = [
        BtreeGistExtension(),
        TrigramExtension(),
        CITextExtension(),
    ]
