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
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace

from .models import Appointment, Party
from .serializers import (
    AppointmentSerializer,
    BarberCreateAppointmentSerializer,
    CancelSerializer,
    RescheduleSerializer,
    availability_payload,
    parse_days,
    parse_uuid,
)
from .services import cancel_appointment, client_free_starts, create_appointment, reschedule_appointment

MAX_AVAILABILITY_DAYS = 14


class BarberAvailabilityView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/availability?service_id=&date_from=&date_to= — свободное время
    по правилам клиента (подсказка для ручной записи)."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        workspace = current_workspace(request)
        service = get_object_or_404(active_services(), pk=parse_uuid(request.query_params, "service_id"))
        days = parse_days(request.query_params, MAX_AVAILABILITY_DAYS)
        return Response(availability_payload(workspace, client_free_starts(workspace, service, days)))


class BarberAppointmentListView(BarberScopedMixin, APIView):
    """GET — календарь за период (?date_from=&date_to=, по датам барбера).
    POST — ручная запись клиента (без предоплаты). Поддерживает Idempotency-Key."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        workspace = current_workspace(request)
        days = parse_days(request.query_params)
        tz = ZoneInfo(workspace.timezone)
        period_start = datetime.combine(days[0], time.min, tzinfo=tz)
        period_end = datetime.combine(days[-1] + timedelta(days=1), time.min, tzinfo=tz)
        appointments = Appointment.objects.filter(start_at__gte=period_start, start_at__lt=period_end).select_related(
            "client"
        )
        return Response(AppointmentSerializer(appointments, many=True).data)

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
