from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.workspaces.models import PayType

from .models import Expense, ShopExpense

MAX_EXPENSE = 1_000_000_000
MAX_PERIOD_DAYS = 366


class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = ["id", "amount", "category", "occurred_on", "comment"]
        read_only_fields = ["id"]

    def validate_amount(self, value: Any) -> Any:
        if not 0 < value <= MAX_EXPENSE:
            raise serializers.ValidationError("Сумма — больше 0")
        return value

    def validate_occurred_on(self, value: date) -> date:
        # Будущая дата почти всегда опечатка: расход вносят, когда деньги уже потрачены.
        if value > date.today() + timedelta(days=1):
            raise serializers.ValidationError("Дата расхода не может быть в будущем")
        return value


class ShopExpenseSerializer(ExpenseSerializer):
    class Meta(ExpenseSerializer.Meta):
        model = ShopExpense  # type: ignore[assignment]  # те же поля и проверки, другая таблица


class PaySettingsSerializer(serializers.Serializer):
    """Оплата мастера (D57): процент от выручки (до 100) или сумма в месяц."""

    pay_type = serializers.ChoiceField(choices=PayType.choices, allow_blank=True)
    pay_value = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal(0))

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["pay_type"] == PayType.PERCENT and attrs["pay_value"] > 100:
            raise serializers.ValidationError({"pay_value": "Процент — не больше 100"})
        if attrs["pay_type"] == PayType.NONE:
            attrs["pay_value"] = Decimal(0)
        return attrs


class PeriodSerializer(serializers.Serializer):
    """?date_from=&date_to= — даты включительно по часам барбера, до года."""

    date_from = serializers.DateField()
    date_to = serializers.DateField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["date_to"] < attrs["date_from"]:
            raise serializers.ValidationError({"date_to": "Конец периода раньше начала"})
        if (attrs["date_to"] - attrs["date_from"]).days >= MAX_PERIOD_DAYS:
            raise serializers.ValidationError({"date_to": "Период — не больше года"})
        return attrs
