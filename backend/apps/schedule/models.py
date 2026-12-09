"""Время хранится «по часам на стене» в часовом поясе барбера (Workspace.timezone):
10:00 — это 10:00 по Ташкенту. В UTC оно переводится при расчёте слотов (этап 4).
"""

from __future__ import annotations

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models
from django.db.models import Func

from apps.core.models import TenantModel


class Weekday(models.IntegerChoices):
    MONDAY = 0, "Понедельник"
    TUESDAY = 1, "Вторник"
    WEDNESDAY = 2, "Среда"
    THURSDAY = 3, "Четверг"
    FRIDAY = 4, "Пятница"
    SATURDAY = 5, "Суббота"
    SUNDAY = 6, "Воскресенье"


class WorkPattern(TenantModel):
    """Рабочие часы в один день недели. Дня нет в графике — значит, это выходной.

    Смены через полночь не поддерживаются (решение по вопросу Q22): end_time > start_time.
    """

    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    break_start = models.TimeField(null=True, blank=True)
    break_end = models.TimeField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["weekday"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "weekday"], name="work_pattern_one_per_weekday"),
            models.CheckConstraint(condition=models.Q(weekday__lte=6), name="work_pattern_weekday_range"),
            models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")), name="work_pattern_order"),
            models.CheckConstraint(
                condition=(
                    models.Q(break_start__isnull=True, break_end__isnull=True)
                    | models.Q(
                        break_start__gt=models.F("start_time"),
                        break_end__gt=models.F("break_start"),
                        break_end__lt=models.F("end_time"),
                    )
                ),
                name="work_pattern_break_inside_day",
            ),
        ]

    def __str__(self) -> str:
        return f"WorkPattern({self.weekday})"


class DateRange(Func):
    function = "daterange"
    output_field = DateRangeField()


class TimeOff(TenantModel):
    """Выходной или отпуск: даты включительно. Один день — starts_on == ends_on."""

    starts_on = models.DateField()
    ends_on = models.DateField()
    note = models.CharField(max_length=200, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["starts_on"]
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_on__gte=models.F("starts_on")), name="time_off_order"),
            # Периоды одного барбера не пересекаются — проверяет сама база.
            ExclusionConstraint(
                name="time_off_no_overlap",
                expressions=[
                    ("workspace", RangeOperators.EQUAL),
                    (DateRange("starts_on", "ends_on", models.Value("[]")), RangeOperators.OVERLAPS),
                ],
            ),
        ]

    def __str__(self) -> str:
        return f"TimeOff({self.starts_on}–{self.ends_on})"
