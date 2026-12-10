# Образ Nginx вместе с собранным Mini App.
# Шаг 1: собрать Mini App (Vite) — получается папка dist со статикой.
FROM node:20-alpine AS miniapp
WORKDIR /build
COPY miniapp/package.json miniapp/package-lock.json ./
RUN npm ci
COPY miniapp/ ./
RUN npm run build

# Шаг 2: Nginx раздаёт статику и проксирует API и webhook бота.
# Официальный образ подставляет переменные окружения в /etc/nginx/templates/*.template.
FROM nginx:1.27-alpine
COPY infra/nginx/templates/ /etc/nginx/templates/
COPY infra/nginx/bootstrap-cert.sh /docker-entrypoint.d/05-bootstrap-cert.sh
RUN chmod +x /docker-entrypoint.d/05-bootstrap-cert.sh && apk add --no-cache openssl
COPY --from=miniapp /build/dist /srv/miniapp
