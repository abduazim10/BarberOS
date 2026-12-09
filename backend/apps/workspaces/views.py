from __future__ import annotations

from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber

from .barber_api import BarberScopedMixin, current_workspace
from .models import WorkspacePhoto
from .photos import add_photo, delete_photo
from .serializers import BookingSettingsSerializer, PhotoSerializer, PhotoUploadSerializer, ProfileSerializer
from .services import get_booking_settings, update_booking_settings, update_profile


class ProfileView(BarberScopedMixin, APIView):
    """GET / PATCH /api/v1/barber/profile — профиль барбера и место работы."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(ProfileSerializer(current_workspace(request)).data)

    def patch(self, request: Request) -> Response:
        workspace = current_workspace(request)
        serializer = ProfileSerializer(workspace, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_profile(request_user(request), workspace, dict(serializer.validated_data))
        return Response(ProfileSerializer(updated).data)


class PhotoListView(BarberScopedMixin, APIView):
    """GET / POST /api/v1/barber/photos — фото барбера и места (POST: multipart, поле image)."""

    permission_classes = [IsBarber]
    parser_classes = [MultiPartParser]

    def get(self, request: Request) -> Response:
        return Response(PhotoSerializer(WorkspacePhoto.objects.all(), many=True).data)

    def post(self, request: Request) -> Response:
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photo = add_photo(request_user(request), serializer.validated_data["image"])
        return Response(PhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


class PhotoDetailView(BarberScopedMixin, APIView):
    """DELETE /api/v1/barber/photos/<id>."""

    permission_classes = [IsBarber]

    def delete(self, request: Request, photo_id: UUID) -> Response:
        # Менеджер и RLS видят только фото этого барбера: чужой ID → 404.
        photo = get_object_or_404(WorkspacePhoto.objects.all(), pk=photo_id)
        delete_photo(request_user(request), photo)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BookingSettingsView(BarberScopedMixin, APIView):
    """GET / PATCH /api/v1/barber/booking-settings — правила записи."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(BookingSettingsSerializer(get_booking_settings()).data)

    def patch(self, request: Request) -> Response:
        current = get_booking_settings()
        serializer = BookingSettingsSerializer(current, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_booking_settings(request_user(request), current, dict(serializer.validated_data))
        return Response(BookingSettingsSerializer(updated).data)
