from __future__ import annotations

from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin

from .models import Service
from .serializers import ServiceSerializer
from .services import active_services, archive_service, create_service, update_service


class ServiceListView(BarberScopedMixin, APIView):
    """GET / POST /api/v1/barber/services — список услуг и добавление новой."""

    shop_owner_area = "services"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(ServiceSerializer(active_services(), many=True).data)

    def post(self, request: Request) -> Response:
        serializer = ServiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = create_service(request_user(request), dict(serializer.validated_data))
        return Response(ServiceSerializer(service).data, status=status.HTTP_201_CREATED)


class ServiceDetailView(BarberScopedMixin, APIView):
    """GET / PATCH / DELETE /api/v1/barber/services/<id>. DELETE переносит услугу в архив."""

    shop_owner_area = "services"

    permission_classes = [IsBarber]

    def get(self, request: Request, service_id: UUID) -> Response:
        return Response(ServiceSerializer(self._get(service_id)).data)

    def patch(self, request: Request, service_id: UUID) -> Response:
        service = self._get(service_id)
        serializer = ServiceSerializer(service, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_service(request_user(request), service, dict(serializer.validated_data))
        return Response(ServiceSerializer(updated).data)

    def delete(self, request: Request, service_id: UUID) -> Response:
        archive_service(request_user(request), self._get(service_id))
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _get(self, service_id: UUID) -> Service:
        # Только услуги этого барбера (менеджер + RLS): чужой ID → 404.
        return get_object_or_404(active_services(), pk=service_id)
