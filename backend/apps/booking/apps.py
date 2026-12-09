from django.apps import AppConfig


class BookingConfig(AppConfig):
    """Записи: расчёт свободного времени, создание, перенос, отмена (раздел 4 спецификации)."""

    name = "apps.booking"
    label = "booking"
