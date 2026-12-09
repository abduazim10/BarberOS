"""Операции миграций для Row Level Security на таблицах барбера."""

from django.db import migrations

_POLICY_EXPR = "workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"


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
