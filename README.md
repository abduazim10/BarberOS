# SalonOS

Онлайн-запись к мастерам-одиночкам через Telegram-бот и Mini App.
Спецификация: [docs/SPEC_v1.1.md](docs/SPEC_v1.1.md).

## Структура

```
backend/   Django + DRF: API, модели, изоляция данных (RLS), Telegram-бот (apps/bot)
miniapp/   Telegram Mini App: Vite + React + TypeScript
infra/     конфигурация PostgreSQL и инфраструктуры
docs/      спецификация и решения
```

## Сервер

Запуск на VPS, HTTPS, обновление, бэкапы и восстановление, мониторинг, нагрузочный тест и пилот —
[docs/OPERATIONS.md](docs/OPERATIONS.md). Боевой состав — `docker-compose.prod.yml`.

## Mini App

Режимы по адресу: `?mode=client&barber=<slug>` — запись клиента (`miniapp/src/client/`),
`?mode=barber` — кабинет барбера (`miniapp/src/barber/`: календарь день/неделя/месяц, карточка записи
с отметкой прихода, ручная запись, клиенты, услуги, график, выходные, правила записи, профиль и фото).
Роль проверяет сервер: без кабинета режим барбера не откроется.

Общие тексты клиента — `i18n.ts`, тексты кабинета — `barber/texts.ts`, даты и цены — `format.ts`
(время всегда по часовому поясу барбера), запросы к API — `api.ts`.

```powershell
cd miniapp
npm install
npm run dev        # Mini App: http://localhost:5173/app/; остальное (сайт, /api, /media, /static) — из Django (localhost:8000)
npm test           # тесты логики
npm run build      # сборка в miniapp/dist
```

Проверка в обычном браузере (без Telegram), только при `DJANGO_DEBUG=true`:

```powershell
python manage.py seed_demo                      # демо-барбер demo_barber и клиент 100000002
python manage.py dev_init_data 100000002        # подписанный initData на 10 минут
python manage.py seed_showcase                  # витрина: клиенты, визиты, финансы, отзывы у demo_barber
python manage.py seed_showcase --reset          # пересоздать витрину (даты — от сегодняшнего дня)
```

Затем откройте `http://localhost:5173/app/?mode=client&barber=demo_barber#tgWebAppData=<вывод команды>`.
Внутри Telegram Mini App работает только по HTTPS-адресу (`MINI_APP_URL` в `.env`, с `/app/` на конце).

Сайт (этап 12): главная — `http://localhost:5173/`, страница барбера — `http://localhost:5173/demo_barber`,
по-узбекски — `?lang=uz`.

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

### Уведомления и напоминания

Сообщения сначала попадают в очередь в PostgreSQL (`apps/notifications`, решение D20) — в той же
транзакции, что и изменение записи. Отправляет их отдельный процесс:

```powershell
python manage.py runworker          # можно запускать несколько копий — дублей не будет
```

Напоминания за 24 и 2 часа и вопрос барберу «Клиент пришёл?» — это строки той же очереди
с отложенным временем отправки. При переносе они пересоздаются, при отмене снимаются.
Ответ Telegram 429 — ждём `retry_after`; 403 (бот заблокирован) — больше не пишем, пока человек не нажмёт /start.

### Админ-панель

`?mode=admin` в Mini App (кнопка «Админ-панель» в боте) — только для `ADMIN_TELEGRAM_IDS`, сессия 30 минут.
Барберы и подписки (активация, продление, тариф, время на оплату, предоплата услуг, остановка,
удаление), приглашения, цены тарифов, журнал. Остановку и удаление нужно подтвердить кнопкой
в чате с ботом. Экспорт — Excel-файл приходит админу в бот. Воркер раз в 10 минут: напоминания
барберам о конце подписки, очередь на удаление (14 дней после остановки), сводка админу в 09:00.
Код — `backend/apps/adminpanel/`, `miniapp/src/admin/`.

### Финансы и метрики

Вкладка «Финансы» в кабинете: доход, возвраты, расходы, прибыль, записи по статусам, средний чек,
новые и повторные клиенты, загрузка, популярные услуги — за сегодня, вчера, неделю, месяц, 90 дней
или свои даты. Формулы — `apps/finance/analytics.py`, эталонные данные — `tests/test_analytics.py`.
API: `GET /api/v1/barber/analytics`, `GET /api/v1/barber/operations`, `POST/DELETE /api/v1/barber/expenses`.

### Предоплата (тариф 2)

Включается, когда у барбера тариф 2 и указана карта (`Профиль и место`). Путь записи:
«ожидает оплаты» (20 минут) → клиент присылает чек в чат → «проверка оплаты» →
барбер жмёт «Деньги пришли» (запись подтверждена, предоплата — в доходы, один раз) или
«Не пришли» (отмена с причиной). Неоплаченные брони снимает воркер. Код — `apps/booking/payments.py`.

```powershell
python manage.py set_plan demo_barber TARIFF_2   # сменить тариф без админ-панели
```

Ссылки бота: `?start=inv_<токен>` — регистрация барбера, `?start=b_<slug>` — запись к барберу,
`/start` без параметра — домашний экран (админ / барбер / выбор барбера / информация о продукте).

## API кабинета барбера

Все запросы — с `Authorization: Bearer <токен>` (выдаётся `POST /api/v1/auth/telegram`).
Чужие ID дают 404: и код, и PostgreSQL (RLS) видят только данные текущего барбера.

| Метод | Адрес | Что делает |
|---|---|---|
| GET, PATCH | `/api/v1/barber/profile` | Профиль и место: имя, описание, адрес, точка на карте, часовой пояс, адрес ссылки, `theme` — интерфейс (`night`, `day` — барберам; `dawn`, `nude` — мастерам и салонам, по тарифу) |
| POST | `/api/v1/barber/map-point` | Точка на карте по ссылке Яндекс Карт: `{link}` → `{latitude, longitude}` |
| GET, POST | `/api/v1/barber/photos` | Фото (POST — multipart, поле `image`; до 6 фото, до 8 МБ) |
| DELETE | `/api/v1/barber/photos/<id>` | Удалить фото |
| GET, POST | `/api/v1/barber/services` | Услуги (`category` — раздел) |
| GET, PATCH, DELETE | `/api/v1/barber/services/<id>` | Услуга (DELETE — в архив) |
| POST, DELETE | `/api/v1/barber/services/<id>/photo` | Фото услуги (multipart, поле `image`) |
| POST, DELETE | `/api/v1/barber/shop/photo` | Обложка шопа (владелец) |
| GET, PUT | `/api/v1/barber/schedule` | Недельный график целиком (`{"days": [...]}`) |
| GET, POST | `/api/v1/barber/time-off` | Выходные и отпуска |
| DELETE | `/api/v1/barber/time-off/<id>` | Удалить выходной |
| GET, PATCH | `/api/v1/barber/booking-settings` | Шаг сетки, минимальное время до записи, горизонт |
| GET, POST | `/api/v1/barber/clients` | База клиентов (`?q=` поиск); POST — клиент вручную (имя, телефон по желанию) |
| GET, PATCH | `/api/v1/barber/clients/<id>` | Карточка: имя, заметки |
| POST | `/api/v1/barber/clients/<id>/link` · `unlink` · `block` · `unblock` | Ссылка привязки к Telegram, отвязка, блокировка |
| GET | `/api/v1/barber/availability?service_id=&date_from=&date_to=` | Свободное время (по правилам клиента) |
| GET, POST | `/api/v1/barber/appointments` | Календарь за период; POST — ручная запись (Idempotency-Key) |
| POST | `/api/v1/barber/appointments/<id>/reschedule` · `cancel` | Перенос в любое время; отмена с обязательной причиной |

### API клиента (Mini App)

Нужен телефон, подтверждённый контактом в боте. Время передаётся с часовым поясом
(`2026-12-14T11:00:00+05:00`); время без пояса отклоняется.

| Метод | Адрес | Что делает |
|---|---|---|
| GET | `/api/v1/client/barbers/<slug>` | Карточка барбера: место, фото, услуги |
| GET | `/api/v1/client/barbers/<slug>/availability?service_id=&date_from=&date_to=` | Свободное время (до 31 дня) |
| POST | `/api/v1/client/barbers/<slug>/appointments` | Записаться (Idempotency-Key) |
| GET | `/api/v1/client/appointments?when=upcoming\|past` | Мои записи у всех барберов |
| POST | `/api/v1/client/appointments/<id>/reschedule` · `cancel` | Перенос — один раз на запись и не позднее чем за 12 ч; отмена — за 24 ч |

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
