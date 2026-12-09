"""Операции миграций для Row Level Security на таблицах барбера."""

from django.db import migrations

_POLICY_EXPR = "workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
_OWN_ROWS_EXPR = "telegram_user_id = NULLIF(current_setting('app.telegram_user_id', true), '')::uuid"


def allow_reading_own_rows(table: str) -> migrations.RunSQL:
    """Дополнительная политика: пользователь может ЧИТАТЬ строки, где он сам указан
    в telegram_user_id, в любом рабочем пространстве (см. tenant.own_records_context).
    Политики PostgreSQL складываются через ИЛИ; на запись эта политика не действует."""
    return migrations.RunSQL(
        sql=f"CREATE POLICY own_rows_read ON {table} FOR SELECT USING ({_OWN_ROWS_EXPR})",
        reverse_sql=f"DROP POLICY IF EXISTS own_rows_read ON {table}",
    )


def allow_reading_rows_of_own_client_cards(table: str) -> migrations.RunSQL:
    """Клиент может ЧИТАТЬ строки, привязанные к его карточкам клиента (client_id),
    у любых барберов — например, свои записи. Карточки ищутся с учётом их собственной
    политики own_rows_read, поэтому чужие карточки в подзапрос не попадают."""
    # Имя таблицы задаёт миграция, а не пользователь, — подстановка в SQL здесь безопасна.
    own_client = (
        f"EXISTS (SELECT 1 FROM clients_client c WHERE c.id = {table}.client_id "  # noqa: S608
        f"AND c.telegram_user_id = NULLIF(current_setting('app.telegram_user_id', true), '')::uuid)"
    )
    return migrations.RunSQL(
        sql=f"CREATE POLICY own_client_rows_read ON {table} FOR SELECT USING ({own_client})",
        reverse_sql=f"DROP POLICY IF EXISTS own_client_rows_read ON {table}",
    )


def enable_tenant_rls(table: str) -> migrations.RunSQL:
    """Включить RLS с политикой изоляции по workspace_id.

    FORCE применяет политику и к владельцу таблицы, поэтому тесты под ролью-владельцем
    проверяют настоящее поведение. Суперпользователь и роли с BYPASSRLS политику обходят.
    """
    return migrations.RunSQL(
        sql=[
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
            f"CREATE POLICY tenant_isolation ON {table} USING ({_POLICY_EXPR}) WITH CHECK ({_POLICY_EXPR})",
        ],
        reverse_sql=[
            f"DROP POLICY IF EXISTS tenant_isolation ON {table}",
            f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
            f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
        ],
    )
