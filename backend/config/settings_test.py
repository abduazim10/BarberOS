"""Настройки для тестов: те же, что основные, но без файла .env.

Тесты не должны зависеть от локального .env (там адреса Docker и настоящий токен бота).
База берётся из переменной окружения DATABASE_URL или из значения по умолчанию в settings.py.
"""

import os

os.environ["DJANGO_SKIP_DOTENV"] = "1"
os.environ.setdefault("DJANGO_DEBUG", "true")

from .settings import *  # noqa: F403
