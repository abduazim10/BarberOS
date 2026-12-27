from __future__ import annotations

from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces.barber_api import BarberScopedMixin
from apps.workspaces.serializers import PhotoUploadSerializer

from .models import Promo, Service
from .serializers import PromoSerializer, ServiceSerializer
from .services import active_services, archive_service, create_service, set_service_photo, update_service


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


class ServicePhotoView(BarberScopedMixin, APIView):
    """POST / DELETE /api/v1/barber/services/<id>/photo — фото услуги (POST: multipart, поле image)."""

    shop_owner_area = "services"
    permission_classes = [IsBarber]
    parser_classes = [MultiPartParser]

    def post(self, request: Request, service_id: UUID) -> Response:
        service = get_object_or_404(active_services(), pk=service_id)
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        set_service_photo(request_user(request), service, serializer.validated_data["image"])
        return Response(ServiceSerializer(service).data)

    def delete(self, request: Request, service_id: UUID) -> Response:
        service = get_object_or_404(active_services(), pk=service_id)
        set_service_photo(request_user(request), service, None)
        return Response(ServiceSerializer(service).data)


class PromoListView(BarberScopedMixin, APIView):
    """GET / POST /api/v1/barber/promos — скидки и промокоды (D58)."""

    shop_owner_area = "promos"
    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(PromoSerializer(Promo.objects.all(), many=True).data)

    def post(self, request: Request) -> Response:
        serializer = PromoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        promo = serializer.save()
        _audit_promo(request, promo, "promo.created")
        return Response(PromoSerializer(promo).data, status=status.HTTP_201_CREATED)


class PromoDetailView(BarberScopedMixin, APIView):
    """PATCH / DELETE /api/v1/barber/promos/<id>. Удалённая скидка в прошлых записях остаётся суммой."""

    shop_owner_area = "promos"
    permission_classes = [IsBarber]

    def patch(self, request: Request, promo_id: UUID) -> Response:
        serializer = PromoSerializer(get_object_or_404(Promo, pk=promo_id), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        promo = serializer.save()
        _audit_promo(request, promo, "promo.updated")
        return Response(PromoSerializer(promo).data)

    def delete(self, request: Request, promo_id: UUID) -> Response:
        promo = get_object_or_404(Promo, pk=promo_id)
        _audit_promo(request, promo, "promo.deleted")
        promo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def _audit_promo(request: Request, promo: Promo, action: str) -> None:
    record_event(
        action=action,
        actor_telegram_id=request_user(request).telegram_id,
        workspace_id=promo.workspace_id,
        object_type="promo",
        object_id=str(promo.id),
        details={"title": promo.title, "code": promo.code, "kind": promo.kind, "value": promo.value},
    )
