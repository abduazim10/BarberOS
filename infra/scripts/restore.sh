#!/bin/sh
# Восстановление базы из бэкапа pg_dump (решение D35). Порядок описан в docs/OPERATIONS.md.
#
#   sh infra/scripts/restore.sh backups/barberos_2027-01-15_0300.dump            — проверка в отдельную базу
#   sh infra/scripts/restore.sh backups/barberos_2027-01-15_0300.dump --replace  — заменить рабочую базу
#
# Без --replace бэкап восстанавливается в базу barberos_restore_check рядом с рабочей:
# так можно проверить копию или достать из неё нужные данные, ничего не ломая.
set -eu

DUMP="${1:?Укажите файл бэкапа: sh infra/scripts/restore.sh backups/<файл>.dump}"
MODE="${2:-}"
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env"
TARGET="barberos_restore_check"
[ "${MODE}" = "--replace" ] && TARGET="barberos"

if [ "${MODE}" = "--replace" ]; then
  printf "Рабочая база будет ЗАМЕНЕНА данными из %s. Введите ДА: " "${DUMP}"
  read -r answer
  [ "${answer}" = "ДА" ] || { echo "Отменено"; exit 1; }
  $COMPOSE stop api bot worker
fi

PSQL="$COMPOSE exec -T postgres psql -U postgres -v ON_ERROR_STOP=1"
$PSQL -d postgres -c "DROP DATABASE IF EXISTS ${TARGET} WITH (FORCE);"
$PSQL -d postgres -c "CREATE DATABASE ${TARGET} OWNER barberos_owner;"
# Права роли приложения на новую базу — как при первом запуске (infra/postgres/init/01-roles.sh).
$PSQL -d "${TARGET}" -c "ALTER SCHEMA public OWNER TO barberos_owner; GRANT USAGE ON SCHEMA public TO barberos_app;"
$COMPOSE exec -T postgres pg_restore -U postgres --dbname="${TARGET}" --no-owner --role=barberos_owner --exit-on-error < "${DUMP}"
$PSQL -d "${TARGET}" -c "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO barberos_app; GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO barberos_app;"

echo "Восстановлено в базу ${TARGET}. Проверка:"
$PSQL -d "${TARGET}" -c "SELECT count(*) AS barbers FROM workspaces_workspace;"
$PSQL -d "${TARGET}" -c "SELECT relname AS rls_tables FROM pg_class WHERE relrowsecurity AND relforcerowsecurity ORDER BY 1;"

if [ "${MODE}" = "--replace" ]; then
  $COMPOSE start api bot worker
  echo "Сервисы снова запущены."
fi
