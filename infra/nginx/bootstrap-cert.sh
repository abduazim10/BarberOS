#!/bin/sh
# Первый запуск: настоящего сертификата Let's Encrypt ещё нет, а без файлов сертификата
# Nginx не стартует. Кладём временный самоподписанный — Nginx поднимается, отвечает на
# проверку Let's Encrypt, после чего infra/scripts/init-https.sh заменяет его настоящим.
set -eu

live="/etc/letsencrypt/live/${DOMAIN}"
if [ ! -f "${live}/fullchain.pem" ]; then
  echo "Временный сертификат для ${DOMAIN} (будет заменён Let's Encrypt)"
  mkdir -p "${live}"
  openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
    -keyout "${live}/privkey.pem" -out "${live}/fullchain.pem" -subj "/CN=${DOMAIN}" >/dev/null 2>&1
fi

# Сертификат обновляется раз в ~60 дней; Nginx перечитывает его раз в 6 часов.
( while :; do sleep 6h; nginx -s reload; done ) &
