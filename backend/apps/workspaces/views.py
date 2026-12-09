from __future__ import annotations

from typing import Any

from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import tenant
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber

from .models import BookingSettings
from .services import get_booking_settings, update_booking_settings


class BarberScopedMixin:
    """Для endpoint-ов барбера: после проверки прав включает контекст его workspace.

    Запрос уже идёт в транзакции (ATOMIC_REQUESTS), поэтому set_config(..., true)
    живёт ровно до конца запроса; TenantResetMiddleware сбрасывает contextvar.
    """

    permission_classes = [IsBarber]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)  # type: ignore[misc]
        tenant.activate(request.workspace.id)  # type: ignore[attr-defined]


class BookingSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingSettings
        fields = ["slot_step_min", "min_lead_min", "max_advance_days"]

    def validate_slot_step_min(self, value: int) -> int:
        if not 5 <= value <= 120 or value % 5:
            raise serializers.ValidationError("Шаг — от 5 до 120 минут, кратно 5")
        return value

    def validate_min_lead_min(self, value: int) -> int:
        if value > 7 * 24 * 60:
            raise serializers.ValidationError("Не больше 7 дней")
        return value

    def validate_max_advance_days(self, value: int) -> int:
        if not 1 <= value <= 365:
            raise serializers.ValidationError("От 1 до 365 дней")
        return value


class BookingSettingsView(BarberScopedMixin, APIView):
    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(BookingSettingsSerializer(get_booking_settings()).data)

    def patch(self, request: Request) -> Response:
        current = get_booking_settings()
        serializer = BookingSettingsSerializer(current, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_booking_settings(request_user(request), current, dict(serializer.validated_data))
        return Response(BookingSettingsSerializer(updated).data)
