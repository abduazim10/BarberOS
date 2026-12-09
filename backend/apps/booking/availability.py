"""Расчёт свободного времени барбера (раздел 4.1 спецификации).

Чистые функции без базы данных: на вход — график, выходные, занятые интервалы,
параметры услуги и правила записи; на выход — список возможных начал записи.
Поэтому этот модуль легко читать и проверять тестами.

Алгоритм для одного дня:
1. Выходной или день недели не рабочий — свободного времени нет.
2. Рабочий день делится перерывом на один или два интервала.
3. Начала записи идут по сетке с шагом барбера (от полуночи: 10:00, 10:15, ...).
4. Подходит начало, если [начало − буфер до, начало + длительность + буфер после)
   целиком внутри рабочего интервала и не пересекается с занятым временем.
5. Для клиентов дополнительно: не раньше «сейчас + минимальное время до записи»
   и не дальше горизонта записи.

Время графика — «по часам на стене» в часовом поясе барбера; результат — моменты
времени с часовым поясом (aware datetime).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

Interval = tuple[datetime, datetime]  # [начало, конец)


@dataclass(frozen=True)
class WorkDay:
    start: time
    end: time
    break_start: time | None = None
    break_end: time | None = None


@dataclass(frozen=True)
class ServiceTiming:
    duration_min: int
    buffer_before_min: int = 0
    buffer_after_min: int = 0

    def visit(self, start: datetime) -> Interval:
        """То, что видит клиент: начало и конец услуги."""
        return start, start + timedelta(minutes=self.duration_min)

    def blocked(self, start: datetime) -> Interval:
        """Время, которое запись занимает у барбера, вместе с буферами."""
        visit_start, visit_end = self.visit(start)
        return (
            visit_start - timedelta(minutes=self.buffer_before_min),
            visit_end + timedelta(minutes=self.buffer_after_min),
        )


@dataclass(frozen=True)
class BookingWindow:
    """Правила записи для клиентов: шаг сетки, минимальное время до записи, горизонт."""

    step_min: int
    min_lead_min: int
    max_advance_days: int


@dataclass(frozen=True)
class Schedule:
    timezone: ZoneInfo
    week: dict[int, WorkDay]  # 0 — понедельник … 6 — воскресенье; нет дня — выходной
    days_off: list[tuple[date, date]]  # периоды выходных, даты включительно
    busy: list[Interval]  # занятое записями время (с буферами)

    def is_day_off(self, day: date) -> bool:
        return any(first <= day <= last for first, last in self.days_off)

    def working_intervals(self, day: date) -> list[Interval]:
        """Рабочие интервалы дня с учётом перерыва. В выходной — пустой список."""
        work_day = self.week.get(day.weekday())
        if work_day is None or self.is_day_off(day):
            return []
        parts = [(work_day.start, work_day.end)]
        if work_day.break_start and work_day.break_end:
            parts = [(work_day.start, work_day.break_start), (work_day.break_end, work_day.end)]
        return [(self._at(day, start), self._at(day, end)) for start, end in parts]

    def is_free(self, interval: Interval) -> bool:
        return not any(_overlaps(interval, taken) for taken in self.busy)

    def _at(self, day: date, moment: time) -> datetime:
        return datetime.combine(day, moment, tzinfo=self.timezone)


def free_starts(
    schedule: Schedule,
    timing: ServiceTiming,
    window: BookingWindow,
    day: date,
    now: datetime,
) -> list[datetime]:
    """Все допустимые для клиента начала записи в этот день."""
    today = now.astimezone(schedule.timezone).date()
    if day < today or day > today + timedelta(days=window.max_advance_days):
        return []
    earliest = now + timedelta(minutes=window.min_lead_min)

    starts: list[datetime] = []
    for work_start, work_end in schedule.working_intervals(day):
        candidate = _first_grid_point(work_start + timedelta(minutes=timing.buffer_before_min), window.step_min)
        while True:
            blocked_from, blocked_to = timing.blocked(candidate)
            if blocked_to > work_end:
                break
            if candidate >= earliest and blocked_from >= work_start and schedule.is_free((blocked_from, blocked_to)):
                starts.append(candidate)
            candidate += timedelta(minutes=window.step_min)
    return starts


def free_starts_by_day(
    schedule: Schedule,
    timing: ServiceTiming,
    window: BookingWindow,
    days: Iterable[date],
    now: datetime,
) -> dict[date, list[datetime]]:
    return {day: free_starts(schedule, timing, window, day, now) for day in days}


def _first_grid_point(moment: datetime, step_min: int) -> datetime:
    """Ближайшая точка сетки (кратная шагу от полуночи) не раньше moment."""
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    minutes_since_midnight = (moment - midnight).total_seconds() / 60
    steps = -(-minutes_since_midnight // step_min)  # округление вверх
    return midnight + timedelta(minutes=steps * step_min)


def _overlaps(first: Interval, second: Interval) -> bool:
    return first[0] < second[1] and second[0] < first[1]
