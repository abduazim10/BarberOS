from __future__ import annotations

from decimal import Decimal
from typing import Any

from rest_framework import serializers

from .models import (
    DURATION_STEP_MIN,
    MAX_BUFFER_MIN,
    MAX_DURATION_MIN,
    MAX_PRICE,
    MIN_DURATION_MIN,
    PrepaymentType,
    Service,
)


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "description",
            "price",
            "duration_min",
            "buffer_before_min",
            "buffer_after_min",
            "prepayment_type",
            "prepayment_value",
            "is_active",
            "sort_order",
        ]
        read_only_fields = ["id"]

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Укажите название услуги")
        return value.strip()

    def validate_price(self, value: Decimal) -> Decimal:
        if not 0 <= value <= MAX_PRICE:
            raise serializers.ValidationError("Цена от 0 до 100 000 000")
        return value

    def validate_duration_min(self, value: int) -> int:
        if not MIN_DURATION_MIN <= value <= MAX_DURATION_MIN or value % DURATION_STEP_MIN:
            raise serializers.ValidationError("Длительность от 5 минут до 12 часов, кратно 5 минутам")
        return value

    def validate_buffer_before_min(self, value: int) -> int:
        return _validate_buffer(value)

    def validate_buffer_after_min(self, value: int) -> int:
        return _validate_buffer(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Правила предоплаты (раздел 3.5): сумма не больше цены, процент от 1 до 100."""
        kind = attrs.get("prepayment_type", getattr(self.instance, "prepayment_type", PrepaymentType.NONE))
        value = attrs.get("prepayment_value", getattr(self.instance, "prepayment_value", None))
        price = attrs.get("price", getattr(self.instance, "price", None))

        if kind == PrepaymentType.NONE:
            attrs["prepayment_value"] = None
        elif value is None:
            raise serializers.ValidationError({"prepayment_value": "Укажите размер предоплаты"})
        elif kind == PrepaymentType.FIXED and not (0 < value <= (price or 0)):
            raise serializers.ValidationError({"prepayment_value": "Сумма предоплаты — больше 0 и не больше цены"})
        elif kind == PrepaymentType.PERCENT and not (1 <= value <= 100):
            raise serializers.ValidationError({"prepayment_value": "Процент от 1 до 100"})
        return attrs


def _validate_buffer(value: int) -> int:
    if value > MAX_BUFFER_MIN:
        raise serializers.ValidationError("Не больше 120 минут")
    return value
