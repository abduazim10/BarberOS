from django.db import migrations, models

import apps.core.ids


class Migration(migrations.Migration):
    initial = True

    dependencies: list = []

    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ("id", models.UUIDField(default=apps.core.ids.uuid7, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("action", models.CharField(max_length=64)),
                ("actor_telegram_id", models.BigIntegerField(blank=True, null=True)),
                ("workspace_id", models.UUIDField(blank=True, null=True)),
                ("object_type", models.CharField(blank=True, max_length=64)),
                ("object_id", models.CharField(blank=True, max_length=64)),
                ("details", models.JSONField(blank=True, default=dict)),
                ("ip", models.GenericIPAddressField(blank=True, null=True)),
                ("request_id", models.CharField(blank=True, max_length=64)),
            ],
            options={
                "indexes": [
                    models.Index(fields=["workspace_id", "-created_at"], name="audit_ws_created_idx"),
                    models.Index(fields=["object_type", "object_id"], name="audit_object_idx"),
                ],
            },
        ),
        migrations.RunSQL(
            sql=[
                """
                CREATE FUNCTION audit_event_append_only() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'audit_auditevent is append-only';
                END;
                $$
                """,
                """
                CREATE TRIGGER audit_event_no_change
                BEFORE UPDATE OR DELETE ON audit_auditevent
                FOR EACH ROW EXECUTE FUNCTION audit_event_append_only()
                """,
            ],
            reverse_sql=[
                "DROP TRIGGER IF EXISTS audit_event_no_change ON audit_auditevent",
                "DROP FUNCTION IF EXISTS audit_event_append_only()",
            ],
        ),
    ]
