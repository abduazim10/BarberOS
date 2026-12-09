#!/bin/sh
# Создаёт роли БД при первом запуске контейнера PostgreSQL.
#  elvori_owner — владелец схемы и таблиц, под ним выполняются миграции и тесты.
#  elvori_app   — роль приложения: только чтение/запись данных, без обхода RLS.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE elvori_owner LOGIN PASSWORD '${ELVORI_OWNER_PASSWORD}' NOSUPERUSER CREATEDB NOBYPASSRLS;
CREATE ROLE elvori_app   LOGIN PASSWORD '${ELVORI_APP_PASSWORD}'   NOSUPERUSER NOBYPASSRLS;

ALTER DATABASE ${POSTGRES_DB} OWNER TO elvori_owner;
ALTER SCHEMA public OWNER TO elvori_owner;
GRANT USAGE ON SCHEMA public TO elvori_app;

ALTER DEFAULT PRIVILEGES FOR ROLE elvori_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO elvori_app;
ALTER DEFAULT PRIVILEGES FOR ROLE elvori_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO elvori_app;
EOSQL
