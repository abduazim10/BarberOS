from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """Исходящие сообщения бота: очередь в БД (outbox) и воркер, который её разбирает (решение D20)."""

    name = "apps.notifications"
    label = "notifications"
