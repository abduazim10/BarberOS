#!/bin/sh
# Миграции выполняются владельцем таблиц, приложение — ролью без обхода RLS.
set -eu

if [ -n "${MIGRATION_DATABASE_URL:-}" ]; then
  DATABASE_URL="$MIGRATION_DATABASE_URL" python manage.py migrate --noinput
fi

exec "$@"
