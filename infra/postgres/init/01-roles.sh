#!/bin/sh
# Создаёт роли БД при первом запуске контейнера PostgreSQL.
#  barberos_owner — владелец схемы и таблиц, под ним выполняются миграции и тесты.
#  barberos_app   — роль приложения: только чтение/запись данных, без обхода RLS.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE barberos_owner LOGIN PASSWORD '${BARBEROS_OWNER_PASSWORD}' NOSUPERUSER CREATEDB NOBYPASSRLS;
CREATE ROLE barberos_app   LOGIN PASSWORD '${BARBEROS_APP_PASSWORD}'   NOSUPERUSER NOBYPASSRLS;

ALTER DATABASE ${POSTGRES_DB} OWNER TO barberos_owner;
ALTER SCHEMA public OWNER TO barberos_owner;
GRANT USAGE ON SCHEMA public TO barberos_app;

ALTER DEFAULT PRIVILEGES FOR ROLE barberos_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO barberos_app;
ALTER DEFAULT PRIVILEGES FOR ROLE barberos_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO barberos_app;
EOSQL
