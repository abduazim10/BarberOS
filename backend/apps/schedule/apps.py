from django.apps import AppConfig


class ScheduleConfig(AppConfig):
    """Рабочее время барбера: недельный график с перерывом, выходные и отпуска."""

    name = "apps.schedule"
    label = "schedule"
