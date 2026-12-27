"""API записей для барбера: календарь, ручная запись, перенос, отмена."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.services import active_services
from apps.clients.models import Client
from apps.core.idempotency import run_idempotent
from apps.finance.models import MoneyEntry, MoneyKind
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace

from .models import Appointment, AppointmentStatus, Party
from .payments import confirm_prepayment, mark_refunded, reject_prepayment
from .serializers import (
    AppointmentSerializer,
    AttendanceSerializer,
    BarberCreateAppointmentSerializer,
    CancelSerializer,
    PaymentDecisionSerializer,
    RescheduleSerializer,
    availability_payload,
    parse_days,
    parse_uuid,
)
from .services import (
    cancel_appointment,
    client_free_starts,
    create_appointment,
    mark_attendance,
    reschedule_appointment,
)

MAX_AVAILABILITY_DAYS = 14


class BarberAvailabilityView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/availability?service_id=&date_from=&date_to= — свободное время
    по правилам клиента (подсказка для ручной записи)."""

    shop_owner_area = "appointments"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        workspace = current_workspace(request)
        service = get_object_or_404(active_services(), pk=parse_uuid(request.query_params, "service_id"))
        days = parse_days(request.query_params, MAX_AVAILABILITY_DAYS)
        return Response(availability_payload(workspace, client_free_starts(workspace, service, days)))


class BarberAppointmentListView(BarberScopedMixin, APIView):
    """GET — календарь за период (?date_from=&date_to=, по датам барбера).
    POST — ручная запись клиента (без предоплаты). Поддерживает Idempotency-Key."""

    shop_owner_area = "appointments"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        workspace = current_workspace(request)
        days = parse_days(request.query_params)
        tz = ZoneInfo(workspace.timezone)
        period_start = datetime.combine(days[0], time.min, tzinfo=tz)
        period_end = datetime.combine(days[-1] + timedelta(days=1), time.min, tzinfo=tz)
        appointments = list(
            Appointment.objects.filter(start_at__gte=period_start, start_at__lt=period_end).select_related(
                "client", "service"
            )
        )
        context = money_flags(appointments)
        return Response(AppointmentSerializer(appointments, many=True, context=context).data)

    def post(self, request: Request) -> Response:
        actor = request_user(request)
        return run_idempotent(request, f"barber:{actor.id}", lambda: self._create(request))

    def _create(self, request: Request) -> Response:
        serializer = BarberCreateAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        appointment = create_appointment(
            workspace=current_workspace(request),
            client=get_object_or_404(Client.objects.all(), pk=data["client_id"]),
            service=get_object_or_404(active_services(), pk=data["service_id"]),
            start_at=data["start_at"],
            by=Party.BARBER,
            actor_telegram_id=request_user(request).telegram_id,
        )
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


class BarberRescheduleView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/appointments/<id>/reschedule — барбер переносит в любое время."""

    shop_owner_area = "appointments"

    permission_classes = [IsBarber]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = RescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = reschedule_appointment(
            get_object_or_404(Appointment.objects.all(), pk=appointment_id),  # чужой ID → 404
            serializer.validated_data["start_at"],
            by=Party.BARBER,
            actor_telegram_id=request_user(request).telegram_id,
        )
        return Response(AppointmentSerializer(appointment).data)


class BarberCancelView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/appointments/<id>/cancel — с обязательной причиной для клиента."""

    shop_owner_area = "appointments"

    permission_classes = [IsBarber]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = cancel_appointment(
            get_object_or_404(Appointment.objects.all(), pk=appointment_id),
            by=Party.BARBER,
            reason=serializer.validated_data["reason"],
            actor_telegram_id=request_user(request).telegram_id,
        )
        return Response(AppointmentSerializer(appointment).data)


class BarberAttendanceView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/appointments/<id>/attendance — «пришёл» с оплатой или «не пришёл».

    То же действие, что кнопки «Клиент пришёл?» в боте, — для записей, которые не отметили вовремя.
    """

    shop_owner_area = "appointments"

    permission_classes = [IsBarber]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = AttendanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = mark_attendance(
            get_object_or_404(Appointment.objects.all(), pk=appointment_id),
            came=serializer.validated_data["came"],
            payment_method=serializer.validated_data["payment_method"],
            actor_telegram_id=request_user(request).telegram_id,
        )
        return Response(AppointmentSerializer(Appointment.objects.select_related("client").get(pk=appointment.pk)).data)


class ClientHistoryView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/clients/<id>/appointments — история записей клиента и итоги для карточки."""

    shop_owner_area = "clients"
    shop_owner_read_only = True

    permission_classes = [IsBarber]
    HISTORY_LIMIT = 100

    def get(self, request: Request, client_id: UUID) -> Response:
        client = get_object_or_404(Client.objects.all(), pk=client_id)  # только клиенты этого барбера
        appointments = list(
            Appointment.objects.filter(client=client)
            .select_related("client", "service")
            .order_by("-start_at")[: self.HISTORY_LIMIT]
        )
        completed = [item for item in appointments if item.status == AppointmentStatus.COMPLETED]
        return Response(
            {
                "visits": len(completed),
                "no_shows": sum(1 for item in appointments if item.status == AppointmentStatus.NO_SHOW),
                # Сумма по цене услуг завершённых визитов; точный учёт с предоплатами — этап 8.
                "total_spent": str(sum((item.price for item in completed), start=0)),
                "appointments": AppointmentSerializer(appointments, many=True, context=money_flags(appointments)).data,
            }
        )


class BarberPaymentDecisionView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/appointments/<id>/payment — «Деньги пришли» / «Не пришли» из кабинета."""

    permission_classes = [IsBarber]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = PaymentDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = get_object_or_404(Appointment.objects.all(), pk=appointment_id)
        actor = request_user(request).telegram_id
        if serializer.validated_data["arrived"]:
            updated = confirm_prepayment(appointment, actor_telegram_id=actor)
        else:
            updated = reject_prepayment(appointment, actor_telegram_id=actor)
        return Response(AppointmentSerializer(Appointment.objects.select_related("client").get(pk=updated.pk)).data)


class BarberRefundView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/appointments/<id>/refund — «Вернул предоплату» (один раз на запись)."""

    permission_classes = [IsBarber]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        appointment = get_object_or_404(Appointment.objects.all(), pk=appointment_id)
        mark_refunded(appointment, actor_telegram_id=request_user(request).telegram_id)
        return Response(AppointmentSerializer(Appointment.objects.select_related("client").get(pk=appointment.pk)).data)


def money_flags(appointments: list[Appointment]) -> dict[str, set[object]]:
    """Какие записи с предоплатой оплачены и по каким отмечен возврат — одним запросом на весь список."""
    ids = [item.id for item in appointments if item.prepayment_amount]
    flags: dict[str, set[object]] = {"paid_ids": set(), "refunded_ids": set()}
    entries = MoneyEntry.objects.filter(appointment_id__in=ids, kind__in=[MoneyKind.PREPAYMENT, MoneyKind.REFUND])
    for appointment_id, kind in entries.values_list("appointment_id", "kind"):
        flags["paid_ids" if kind == MoneyKind.PREPAYMENT else "refunded_ids"].add(appointment_id)
    return flags
