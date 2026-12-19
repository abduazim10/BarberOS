# BarberOS: запуск и обслуживание на сервере

Инструкция для одного VPS: Ubuntu 24.04, 2 ядра, 4 ГБ памяти, 40 ГБ диска, домен `barberos.uz`.
Всё запускается через Docker Compose (`docker-compose.prod.yml`).

```
Интернет ─► Nginx (80/443, HTTPS) ─┬─► Mini App (статика)
                                   ├─► /api/   → api (gunicorn, Django)
                                   ├─► /telegram/webhook → bot (aiogram)
                                   └─► /media/ → фото мест
            worker  — уведомления, напоминания, брони, подписки
            backup  — pg_dump каждую ночь в 03:00
            postgres, redis — только во внутренней сети
```

## 1. Подготовка сервера (один раз)

1. Купить VPS и включить у хостинга платные снимки диска (бэкап хостинга).
2. В DNS домена `barberos.uz` направить запись `A` на IP сервера.
3. На сервере:

```sh
apt update && apt install -y docker.io docker-compose-v2 git
ufw allow 22,80,443/tcp && ufw enable          # наружу — только SSH и веб
git clone https://github.com/abduazim10/BarberOS.git /opt/barberos
cd /opt/barberos
cp .env.production.example .env                 # и заполнить (см. ниже)
chmod 600 .env
```

4. Заполнить `.env`: пароли и ключи — длинные случайные строки
   (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`), токен бота, свой Telegram ID
   в `ADMIN_TELEGRAM_IDS`. В `DATABASE_URL` и `MIGRATION_DATABASE_URL` подставить те же пароли.
   В аккаунте Telegram админа включить облачный пароль (раздел 3.10).

## 2. Первый запуск

```sh
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
sh infra/scripts/init-https.sh you@example.com   # настоящий сертификат Let's Encrypt
docker compose -f docker-compose.prod.yml --env-file .env ps
curl -fsS https://barberos.uz/health/ready && curl -fsS https://barberos.uz/health/queue
```

Миграции выполняются при старте `api` ролью-владельцем; приложение работает ролью без обхода RLS.
Бот при старте сам регистрирует webhook `https://barberos.uz/telegram/webhook` с секретом.

## 3. Обновление

```sh
cd /opt/barberos && git pull
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```

## 4. Бэкапы и восстановление (D35)

- **Снимки хостинга** — весь диск, хранятся у хостинга вне сервера. Главная защита.
- **Ночной `pg_dump`** — контейнер `backup`, 03:00 по Ташкенту, папка `/opt/barberos/backups`,
  хранится 14 дней. Папка на диске, поэтому попадает и в снимки хостинга.
- **Ночной архив фото** — там же и в то же время: `media_<дата>.tar.gz` (фото барберов из тома `media`).
  Вернуть фото после аварии:
  `docker compose -f docker-compose.prod.yml run --rm --entrypoint sh -v ./backups:/backups api -c "tar -xzf /backups/media_<дата>.tar.gz -C /app/media"`

Проверка восстановления (раз в месяц и после крупных обновлений) — в отдельную базу,
рабочая не затрагивается:

```sh
sh infra/scripts/restore.sh backups/barberos_<дата>.dump
```

Скрипт показывает число барберов и список таблиц с RLS в восстановленной базе.
Заменить рабочую базу (только при аварии; скрипт попросит ввести «ДА»):

```sh
sh infra/scripts/restore.sh backups/barberos_<дата>.dump --replace
```

Пробное восстановление уже проведено на копии рабочей базы разработки: число барберов,
пользователей, записей журнала, клиентов, записей и денежных операций совпало; RLS на месте
(роль приложения без контекста барбера видит 0 клиентов).

## 5. Мониторинг

- `https://barberos.uz/health/ready` — API и база отвечают (200 / 503).
- `https://barberos.uz/health/queue` — воркер жив: 503, если сообщения ждут отправки дольше 5 минут.

Оба адреса можно поставить в любой бесплатный сервис проверки доступности (например, раз в 5 минут).
Уведомлений об ошибках (Sentry) нет — решение D34; ошибки видны в логах:

```sh
docker compose -f docker-compose.prod.yml logs --since 1h api worker bot
```

Логи в JSON, токен бота вычищается, телефоны маскируются.

## 6. Нагрузочный тест (раздел 10: p95 ≤ 500 мс)

Перед пилотом, на сервере:

```sh
C="docker compose -f docker-compose.prod.yml --env-file .env"
$C exec api python manage.py loadtest_data --create --clients 50 --confirm
# Скрипт запускается на самом сервере: нужен только стандартный Python 3, токен — из .env.
TELEGRAM_BOT_TOKEN="$(grep -E '^TELEGRAM_BOT_TOKEN=' .env | cut -d= -f2- | tr -d '\"')" \
  python3 infra/loadtest/loadtest.py --base-url https://barberos.uz --users 50 --seconds 120
$C exec api python manage.py loadtest_data --delete --confirm
```

Тестовые люди помечены «бот заблокирован» — ни одно сообщение им не уходит. В конце скрипт
печатает p50/p95 по каждому адресу и вердикт. Локальный прогон на сервере разработки проверил
только сам скрипт: цифры Windows и `runserver` к боевым отношения не имеют.

## 7. Пилот

1. В админ-панели: «Приглашения» → «Создать приглашение» → отправить барберу.
2. Барбер регистрируется, заполняет профиль, услуги и график.
3. «Барберы» → барбер → «Активировать» (тариф и срок).
4. Барбер рассылает свою ссылку клиентам.
5. Первую неделю — каждый день смотреть сводку и `/health/queue`.
