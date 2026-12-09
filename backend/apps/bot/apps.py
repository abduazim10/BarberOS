from django.apps import AppConfig


class BotConfig(AppConfig):
    """Telegram-бот BarberOS. Логика диалогов — в flows.py (обычный Django-код),
    транспорт aiogram — в handlers.py и telegram_app.py."""

    name = "apps.bot"
    label = "bot"
