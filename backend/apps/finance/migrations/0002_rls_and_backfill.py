from django.db import migrations

from apps.core.rls import enable_tenant_rls


def backfill_payments(apps, schema_editor):  # type: ignore[no-untyped-def]
    """Оплаты уже завершённых визитов (этап 6 сохранял только способ оплаты, D25).

    Таблицы барбера под RLS, поэтому идём по каждому кабинету, включая его контекст.
    """
    from apps.core.ids import uuid7

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT id FROM workspaces_workspace")
        workspace_ids = [row[0] for row in cursor.fetchall()]
        for workspace_id in workspace_ids:
            cursor.execute("SELECT set_config('app.workspace_id', %s, true)", [str(workspace_id)])
            cursor.execute(
                "SELECT id, price, payment_method, COALESCE(attendance_marked_at, end_at) "
                "FROM booking_appointment WHERE status = 'completed' AND payment_method <> ''"
            )
            for appointment_id, price, method, occurred_at in cursor.fetchall():
                cursor.execute(
                    "INSERT INTO finance_moneyentry "
                    "(id, created_at, updated_at, workspace_id, appointment_id, kind, method, amount, occurred_at) "
                    "VALUES (%s, now(), now(), %s, %s, 'payment', %s, %s, %s) ON CONFLICT DO NOTHING",
                    [uuid7(), workspace_id, appointment_id, method, price, occurred_at],
                )
        cursor.execute("SELECT set_config('app.workspace_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial"), ("booking", "0005_prepayment")]

    operations = [
        enable_tenant_rls("finance_moneyentry"),
        migrations.RunPython(backfill_payments, migrations.RunPython.noop),
    ]
