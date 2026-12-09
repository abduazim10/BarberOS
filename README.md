# BarberOS

Онлайн-запись к мастерам-одиночкам через Telegram-бот и Mini App.
Спецификация: [docs/SPEC_v1.1.md](docs/SPEC_v1.1.md).

## Структура

```
backend/   Django + DRF: API, модели, изоляция данных (RLS)
infra/     конфигурация PostgreSQL и инфраструктуры
docs/      спецификация и решения
```

Бот (`bot/`) и Mini App (`miniapp/`) появятся на этапах 2 и 5.

## Запуск локально (Docker)

Нужен Docker Desktop.

```powershell
Copy-Item .env.example .env   # затем заполнить пароли
docker compose up --build
```

- API: http://localhost:8000
- Документация API (в режиме отладки): http://localhost:8000/api/docs/
- Проверки: `/health/live`, `/health/ready`

## Telegram-бот

Логика диалогов — `backend/apps/bot/flows.py` (обычный Django-код, покрыт тестами),
доставка сообщений через aiogram — `handlers.py`, запуск — `telegram_app.py`.

```powershell
python manage.py runbot             # локально: polling, публичный HTTPS не нужен
python manage.py runbot --webhook   # production: webhook за Nginx (нужны TELEGRAM_WEBHOOK_URL и _SECRET)
python manage.py create_invite      # одноразовая ссылка-приглашение барбера (до админ-панели)
```

Ссылки бота: `?start=inv_<токен>` — регистрация барбера, `?start=b_<slug>` — запись к барберу,
`/start` без параметра — домашний экран (админ / барбер / выбор барбера / информация о продукте).

## База данных и изоляция

- `barberos_owner` — владелец таблиц: миграции и тесты.
- `barberos_app` — роль приложения: только данные, без обхода RLS.
- Каждая таблица с `workspace_id` защищена Row Level Security: строки видны только
  при установленном `app.workspace_id`. Без него запрос возвращает 0 строк.

## Тесты

Тесты требуют PostgreSQL и роль **без** SUPERUSER/BYPASSRLS (иначе RLS не проверяется —
отдельный тест это ловит).

```powershell
docker compose up -d postgres
docker compose run --rm -e DATABASE_URL=postgres://barberos_owner:<пароль>@postgres:5432/barberos backend pytest
```

Без Docker подойдёт любой локальный PostgreSQL 16, если создать в нём роль для тестов:

```sql
CREATE ROLE barberos_owner LOGIN PASSWORD 'barberos_owner' NOSUPERUSER CREATEDB NOBYPASSRLS;
CREATE DATABASE barberos OWNER barberos_owner;
```

```powershell
$env:DJANGO_DEBUG="true"; $env:DATABASE_URL="postgres://barberos_owner:barberos_owner@localhost:5432/barberos"; pytest
```

Проверки качества: `ruff check .`, `ruff format --check .`, `mypy .`,
`python manage.py makemigrations --check --dry-run`.
