from __future__ import annotations

from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace

from .models import TimeOff, WorkPattern
from .serializers import TimeOffSerializer, WeekScheduleSerializer, WorkDaySerializer
from .services import add_time_off, delete_time_off, replace_week, today_for


class WeekScheduleView(BarberScopedMixin, APIView):
    """GET / PUT /api/v1/barber/schedule — недельный график целиком.

    Формат: {"days": [{"weekday": 0, "start_time": "10:00", "end_time": "20:00",
                       "break_start": "13:00", "break_end": "14:00"}, ...]}
    """

    shop_owner_area = "schedule"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response({"days": WorkDaySerializer(WorkPattern.objects.all(), many=True).data})

    def put(self, request: Request) -> Response:
        serializer = WeekScheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        days = replace_week(request_user(request), current_workspace(request), serializer.validated_data["days"])
        return Response({"days": WorkDaySerializer(days, many=True).data})


class TimeOffListView(BarberScopedMixin, APIView):
    """GET / POST /api/v1/barber/time-off — выходные и отпуска (GET — с сегодняшнего дня)."""

    shop_owner_area = "time_off"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        upcoming = TimeOff.objects.filter(ends_on__gte=today_for(current_workspace(request)))
        return Response(TimeOffSerializer(upcoming, many=True).data)

    def post(self, request: Request) -> Response:
        workspace = current_workspace(request)
        serializer = TimeOffSerializer(data=request.data, context={"today": today_for(workspace)})
        serializer.is_valid(raise_exception=True)
        time_off = add_time_off(request_user(request), workspace, dict(serializer.validated_data))
        return Response(TimeOffSerializer(time_off).data, status=status.HTTP_201_CREATED)


class TimeOffDetailView(BarberScopedMixin, APIView):
    """DELETE /api/v1/barber/time-off/<id>."""

    shop_owner_area = "time_off"

    permission_classes = [IsBarber]

    def delete(self, request: Request, time_off_id: UUID) -> Response:
        time_off = get_object_or_404(TimeOff.objects.all(), pk=time_off_id)  # чужой ID → 404
        delete_time_off(request_user(request), time_off)
        return Response(status=status.HTTP_204_NO_CONTENT)
