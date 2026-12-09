from __future__ import annotations

from datetime import timedelta
from typing import Any

from rest_framework import serializers

from .models import TimeOff, WorkPattern

MAX_TIME_OFF_DAYS = 366


class WorkDaySerializer(serializers.ModelSerializer):
    """Один рабочий день недели: 0 — понедельник … 6 — воскресенье."""

    class Meta:
        model = WorkPattern
        fields = ["weekday", "start_time", "end_time", "break_start", "break_end"]
        # Уникальность дня проверяется на уровне всей недели (WeekScheduleSerializer).
        validators: list = []

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start, end = attrs["start_time"], attrs["end_time"]
        break_start, break_end = attrs.get("break_start"), attrs.get("break_end")
        if end <= start:
            raise serializers.ValidationError("Конец рабочего дня должен быть позже начала (без смен через полночь)")
        if (break_start is None) != (break_end is None):
            raise serializers.ValidationError("Укажите и начало, и конец перерыва")
        if break_start is not None and break_end is not None and not (start < break_start < break_end < end):
            raise serializers.ValidationError("Перерыв должен быть внутри рабочего дня")
        return attrs


class WeekScheduleSerializer(serializers.Serializer):
    """Вся неделя целиком. Дня нет в списке — значит, это выходной."""

    days = WorkDaySerializer(many=True)

    def validate_days(self, days: list[dict[str, Any]]) -> list[dict[str, Any]]:
        weekdays = [day["weekday"] for day in days]
        if len(weekdays) != len(set(weekdays)):
            raise serializers.ValidationError("Каждый день недели можно указать только один раз")
        return sorted(days, key=lambda day: day["weekday"])


class TimeOffSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimeOff
        fields = ["id", "starts_on", "ends_on", "note"]
        read_only_fields = ["id"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        starts_on, ends_on = attrs["starts_on"], attrs["ends_on"]
        if ends_on < starts_on:
            raise serializers.ValidationError({"ends_on": "Дата окончания раньше даты начала"})
        if ends_on - starts_on > timedelta(days=MAX_TIME_OFF_DAYS):
            raise serializers.ValidationError({"ends_on": "Не больше года за один раз"})
        today = self.context["today"]  # «сегодня» в часовом поясе барбера
        if starts_on < today:
            raise serializers.ValidationError({"starts_on": "Нельзя отметить выходной в прошлом"})
        return attrs
