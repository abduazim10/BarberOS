"""Настройки Django. Все значения окружения читаются здесь; пример — в .env.example."""

from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# Тесты (config/settings_test.py) не читают .env, чтобы не зависеть от локальных настроек и секретов.
if not env.bool("DJANGO_SKIP_DOTENV", default=False):
    environ.Env.read_env(BASE_DIR.parent / ".env", overwrite=False)

DEBUG = env.bool("DJANGO_DEBUG", default=False)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY обязателен вне режима отладки")
    SECRET_KEY = "dev-only-insecure-key"  # noqa: S105

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.postgres",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    "apps.core",
    "apps.identity",
    "apps.workspaces",
    "apps.clients",
    "apps.catalog",
    "apps.schedule",
    "apps.booking",
    "apps.finance",
    "apps.reviews",
    "apps.notifications",
    "apps.adminpanel",
    "apps.audit",
    "apps.bot",
    "apps.web",
]

MIDDLEWARE = [
    "apps.core.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.TenantResetMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# --- База данных -------------------------------------------------------------
# Приложение подключается ролью barberos_app (без обхода RLS).
# Миграции — ролью barberos_owner (см. docker/entrypoint.sh).
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgres://barberos_owner:barberos_owner@localhost:5432/barberos",
    )
}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Кэш (лимиты запросов) -------------------------------------------------------
REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- Локализация -----------------------------------------------------------------
LANGUAGE_CODE = "ru"
LANGUAGES = [("ru", "Русский"), ("uz", "O‘zbekcha")]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Стили и картинки сайта (apps/web/static). В production их раздаёт Nginx из /srv/static.
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Загруженные фото мест. В production их раздаёт Nginx (или объектное хранилище).
MEDIA_URL = "/media/"
MEDIA_ROOT = env.path("MEDIA_ROOT", default=BASE_DIR / "media")
# Лимит размера тела запроса с файлом (фото до 8 МБ).
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# --- API -------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.identity.authentication.SessionTokenAuthentication"],
    # По умолчанию доступ закрыт; каждый endpoint обязан явно объявить права (см. тест мета-прав).
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.DefaultPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Общий лимит для всех вошедших пользователей (раздел 8, п. 8): защищает API от скриптов.
    # Mini App при открытии делает несколько запросов, поэтому лимит с запасом.
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.UserRateThrottle"],
    # Сколько прокси стоит перед Django (в боевой схеме — один Nginx). Без этого лимиты для
    # невошедших (вход) считали бы всех клиентов одним адресом Nginx и блокировали всех разом.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=None),
    "DEFAULT_THROTTLE_RATES": {
        "user": env("THROTTLE_USER", default="300/min"),
        "auth": env("THROTTLE_AUTH", default="20/min"),
        # Создание записей клиентом: защита от скрипта, который занимает все слоты.
        "booking": env("THROTTLE_BOOKING", default="20/min"),
    },
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "BarberOS API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = False

# --- Telegram ----------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", default="")
ADMIN_TELEGRAM_IDS = frozenset(int(x) for x in env.list("ADMIN_TELEGRAM_IDS", default=[]) if x.strip())
INIT_DATA_MAX_AGE_SECONDS = env.int("INIT_DATA_MAX_AGE_SECONDS", default=600)
SESSION_TTL_SECONDS = env.int("SESSION_TTL_SECONDS", default=12 * 3600)
ADMIN_SESSION_TTL_SECONDS = env.int("ADMIN_SESSION_TTL_SECONDS", default=30 * 60)

# Username бота без @ — нужен для ссылок вида t.me/<бот>?start=...
TELEGRAM_BOT_USERNAME = env("TELEGRAM_BOT_USERNAME", default="")
# Адрес Mini App (появится на этапе 5). Пока пусто — кнопки «Открыть» в боте не показываются.
MINI_APP_URL = env("MINI_APP_URL", default="")
# Username администратора без @ — для кнопки «Я мастер — хочу подключиться».
ADMIN_CONTACT_USERNAME = env("ADMIN_CONTACT_USERNAME", default="")
# Webhook (production). Секрет проверяется в заголовке X-Telegram-Bot-Api-Secret-Token.
TELEGRAM_WEBHOOK_URL = env("TELEGRAM_WEBHOOK_URL", default="")
TELEGRAM_WEBHOOK_SECRET = env("TELEGRAM_WEBHOOK_SECRET", default="")
# Сколько дней действует приглашение барбера (раздел 3.2 спецификации).
INVITE_TTL_DAYS = env.int("INVITE_TTL_DAYS", default=7)

# --- Безопасность ----------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# --- Логи --------------------------------------------------------------------------
LOG_LEVEL = env("LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_id": {"()": "apps.core.logging.RequestIdFilter"},
        "redact": {"()": "apps.core.logging.RedactSecretsFilter"},
    },
    "formatters": {"json": {"()": "apps.core.logging.JsonFormatter"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_id", "redact"],
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        # httpx/urllib3 пишут URL запросов, а в URL Bot API есть токен бота.
        "httpx": {"level": "WARNING"},
        "urllib3": {"level": "WARNING"},
    },
}

# --- Sentry ------------------------------------------------------------------------
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    from apps.core.logging import sentry_before_send

    sentry_sdk.init(dsn=SENTRY_DSN, send_default_pii=False, before_send=sentry_before_send)
