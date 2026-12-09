"""Расчёт свободного времени (booking/availability.py) — чистые функции, без базы."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from apps.booking.availability import BookingWindow, Schedule, ServiceTiming, WorkDay, free_starts

TASHKENT = ZoneInfo("Asia/Tashkent")
DAY = date(2026, 12, 14)  # понедельник
NOW = datetime(2026, 12, 10, 9, 0, tzinfo=TASHKENT)
WINDOW = BookingWindow(step_min=30, min_lead_min=60, max_advance_days=30)
HOUR = ServiceTiming(duration_min=60)


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=TASHKENT)


def schedule(**overrides: object) -> Schedule:
    params: dict = {
        "timezone": TASHKENT,
        "week": {0: WorkDay(time(10), time(14))},
        "days_off": [],
        "busy": [],
    }
    params.update(overrides)
    return Schedule(**params)


def test_slots_follow_the_grid_and_fit_the_day() -> None:
    assert free_starts(schedule(), HOUR, WINDOW, DAY, NOW) == [
        at(10),
        at(10, 30),
        at(11),
        at(11, 30),
        at(12),
        at(12, 30),
        at(13),
    ]


def test_break_splits_the_day() -> None:
    week = {0: WorkDay(time(10), time(14), break_start=time(11), break_end=time(12))}
    assert free_starts(schedule(week=week), HOUR, WINDOW, DAY, NOW) == [at(10), at(12), at(12, 30), at(13)]


def test_buffers_must_fit_inside_working_hours() -> None:
    timing = ServiceTiming(duration_min=60, buffer_before_min=15, buffer_after_min=15)
    # Начало не раньше 10:15 (буфер до) → первая точка сетки 10:30; конец с буфером не позже 14:00.
    assert free_starts(schedule(), timing, WINDOW, DAY, NOW) == [at(10, 30), at(11), at(11, 30), at(12), at(12, 30)]


def test_busy_time_is_skipped() -> None:
    busy = [(at(11), at(12))]
    assert free_starts(schedule(busy=busy), HOUR, WINDOW, DAY, NOW) == [at(10), at(12), at(12, 30), at(13)]


def test_day_off_and_non_working_weekday_have_no_slots() -> None:
    assert free_starts(schedule(days_off=[(DAY, DAY)]), HOUR, WINDOW, DAY, NOW) == []
    assert free_starts(schedule(), HOUR, WINDOW, DAY + timedelta(days=1), NOW) == []  # вторник не рабочий


def test_min_lead_time_and_horizon() -> None:
    now_on_the_day = at(10, 10)  # уже идёт рабочий день; минимум 60 минут до записи
    assert free_starts(schedule(), HOUR, WINDOW, DAY, now_on_the_day)[0] == at(11, 30)
    far_away = DAY + timedelta(days=WINDOW.max_advance_days + 7)
    week = {far_away.weekday(): WorkDay(time(10), time(14))}
    assert free_starts(schedule(week=week), HOUR, WINDOW, far_away, NOW) == []


def test_past_day_has_no_slots() -> None:
    assert free_starts(schedule(), HOUR, WINDOW, DAY, at(15, day=DAY + timedelta(days=1))) == []


def test_results_carry_the_barber_timezone() -> None:
    first = free_starts(schedule(), HOUR, WINDOW, DAY, NOW)[0]
    assert first.utcoffset() == timedelta(hours=5)
