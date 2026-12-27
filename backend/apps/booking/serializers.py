from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.http import QueryDict
from rest_framework import serializers

from apps.finance.services import has_refund, prepaid_amount
from apps.workspaces.models import Workspace

from .models import Appointment
from .services import CLIENT_RESCHEDULE_LIMIT

MAX_RANGE_DAYS = 62


class AwareDateTimeField(serializers.DateTimeField):
    """Дата и время ОБЯЗАТЕЛЬНО с часовым поясом (2026-12-10T15:00:00+05:00).

    Без пояса «15:00» можно понять по-разному (Ташкент или UTC) — такую запись отклоняем.
    """

    def enforce_timezone(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise serializers.ValidationError("Укажите время с часовым поясом, например 2026-12-10T15:00:00+05:00")
        return super().enforce_timezone(value)


class DateRangeSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["date_to"] < attrs["date_from"]:
            raise serializers.ValidationError({"date_to": "Конец периода раньше начала"})
        if (attrs["date_to"] - attrs["date_from"]).days >= MAX_RANGE_DAYS:
            raise serializers.ValidationError({"date_to": f"Период — не больше {MAX_RANGE_DAYS} дней"})
        return attrs


def parse_days(query: QueryDict, max_days: int = MAX_RANGE_DAYS) -> list[date]:
    """?date_from=...&date_to=... → список дней (с проверкой периода)."""
    serializer = DateRangeSerializer(data=query)
    serializer.is_valid(raise_exception=True)
    first, last = serializer.validated_data["date_from"], serializer.validated_data["date_to"]
    if (last - first).days >= max_days:
        raise serializers.ValidationError({"date_to": f"Период — не больше {max_days} дней"})
    return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]


def parse_uuid(query: QueryDict, name: str) -> UUID:
    """UUID из параметра запроса; неверное значение → ошибка 400, а не 500."""
    field = serializers.UUIDField()
    try:
        return field.to_internal_value(query.get(name, ""))
    except serializers.ValidationError as error:
        raise serializers.ValidationError({name: error.detail}) from error


def availability_payload(workspace: Workspace, starts_by_day: dict[date, list[datetime]]) -> dict[str, Any]:
    """Свободное время по дням; время — по часам барбера, с часовым поясом."""
    tz = ZoneInfo(workspace.timezone)
    return {
        "timezone": workspace.timezone,
        "days": [
            {"date": day.isoformat(), "starts": [moment.astimezone(tz).isoformat() for moment in starts]}
            for day, starts in starts_by_day.items()
        ],
    }


class ClientShortSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    phone = serializers.CharField()
    has_telegram = serializers.SerializerMethodField()

    def get_has_telegram(self, client: Any) -> bool:
        return client.telegram_user_id is not None


class AppointmentSerializer(serializers.ModelSerializer):
    """Запись глазами барбера."""

    client = ClientShortSerializer()
    prepayment_paid = serializers.SerializerMethodField()
    prepayment_refunded = serializers.SerializerMethodField()
    service_photo = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "client",
            "service_id",
            "service_name",
            "service_photo",
            "price",
            "discount",
            "duration_min",
            "start_at",
            "end_at",
            "status",
            "created_by",
            "cancelled_by",
            "cancel_reason",
            "version",
            "payment_method",
            "attendance_marked_at",
            "prepayment_amount",
            "hold_expires_at",
            "payment_claimed_at",
            "prepayment_paid",
            "prepayment_refunded",
            "client_reply",  # ответ клиента на «Получится прийти?» (D37)
            "client_replied_at",
        ]

    def get_service_photo(self, appointment: Appointment) -> str | None:
        return appointment.service.photo.url if appointment.service.photo else None

    def get_prepayment_paid(self, appointment: Appointment) -> bool:
        """Барбер подтвердил предоплату («Деньги пришли»)."""
        paid = self.context.get("paid_ids")
        if paid is not None:
            return appointment.id in paid
        return bool(appointment.prepayment_amount) and prepaid_amount(appointment) > 0

    def get_prepayment_refunded(self, appointment: Appointment) -> bool:
        """Отмечен ли возврат предоплаты. Список записей передаёт готовый набор в context."""
        refunded = self.context.get("refunded_ids")
        if refunded is not None:
            return appointment.id in refunded
        return has_refund(appointment)


class MyAppointmentSerializer(serializers.ModelSerializer):
    """Запись глазами клиента: без чужих данных, с именем барбера."""

    barber = serializers.SerializerMethodField()
    # Остался ли у клиента перенос этой записи (решение D19). Срок 12 часов Mini App считает сам.
    can_reschedule = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "barber",
            "service_id",  # нужен Mini App, чтобы подобрать новое время при переносе
            "service_name",
            "price",
            "discount",
            "duration_min",
            "start_at",
            "end_at",
            "status",
            "cancelled_by",
            "cancel_reason",
            "can_reschedule",
            "prepayment_amount",
            "hold_expires_at",
            "payment",
        ]

    def get_payment(self, appointment: Appointment) -> dict[str, str] | None:
        """Реквизиты для перевода — только пока запись ждёт оплату и только её клиенту."""
        if appointment.status != "awaiting_payment":
            return None
        workspace = self.context["workspaces"][appointment.workspace_id]
        return {"card_number": workspace.card_number, "card_holder": workspace.card_holder}

    def get_can_reschedule(self, appointment: Appointment) -> bool:
        return appointment.client_reschedule_count < CLIENT_RESCHEDULE_LIMIT

    def get_barber(self, appointment: Appointment) -> dict[str, str]:
        workspace = self.context["workspaces"][appointment.workspace_id]
        return {"slug": workspace.slug, "display_name": workspace.display_name, "timezone": workspace.timezone}


class BarberCreateAppointmentSerializer(serializers.Serializer):
    client_id = serializers.UUIDField()
    service_id = serializers.UUIDField()
    start_at = AwareDateTimeField()


class ClientCreateAppointmentSerializer(serializers.Serializer):
    service_id = serializers.UUIDField()
    start_at = AwareDateTimeField()
    promo_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class RescheduleSerializer(serializers.Serializer):
    start_at = AwareDateTimeField()


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class PaymentDecisionSerializer(serializers.Serializer):
    """Решение барбера по чеку: деньги пришли или нет (раздел 3.5, п. 5)."""

    arrived = serializers.BooleanField()


class AttendanceSerializer(serializers.Serializer):
    """Отметка прихода вручную из календаря (раздел 3.8): пришёл + способ оплаты или «неявка»."""

    came = serializers.BooleanField()
    payment_method = serializers.ChoiceField(choices=["cash", "card"], required=False, allow_blank=True, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["came"] and not attrs["payment_method"]:
            raise serializers.ValidationError({"payment_method": "Укажите способ оплаты"})
        return attrs
