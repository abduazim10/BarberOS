#!/bin/sh
# Первый выпуск сертификата Let's Encrypt для домена из .env (DOMAIN).
# Запускать один раз на сервере после `docker compose ... up -d`, когда домен уже указывает на сервер:
#
#   sh infra/scripts/init-https.sh you@example.com
#
# Дальше сертификат продлевает контейнер certbot.
set -eu

EMAIL="${1:?Укажите e-mail для уведомлений Let's Encrypt: sh infra/scripts/init-https.sh you@example.com}"
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env"
DOMAIN="$(grep -E '^DOMAIN=' .env | cut -d= -f2)"

echo "Выпускаю сертификат для ${DOMAIN}…"
# Временный самоподписанный сертификат убираем, чтобы certbot создал настоящий на его месте.
$COMPOSE run --rm --entrypoint sh certbot -c "rm -rf /etc/letsencrypt/live/${DOMAIN} /etc/letsencrypt/archive/${DOMAIN} /etc/letsencrypt/renewal/${DOMAIN}.conf"
$COMPOSE run --rm --entrypoint certbot certbot certonly --webroot -w /var/www/certbot \
  -d "${DOMAIN}" --email "${EMAIL}" --agree-tos --no-eff-email --non-interactive
$COMPOSE exec nginx nginx -s reload
echo "Готово: https://${DOMAIN}"
