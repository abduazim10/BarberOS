from __future__ import annotations

from uuid import UUID

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber

from . import shops
from .barber_api import BarberScopedMixin, current_workspace
from .links import point_from_link
from .models import Shop, WorkspacePhoto, remember_old_slug
from .photos import add_photo, delete_photo, replace_photo
from .serializers import (
    BookingSettingsSerializer,
    MapLinkSerializer,
    PhotoSerializer,
    PhotoUploadSerializer,
    ProfileSerializer,
    clean_slug,
)
from .services import get_booking_settings, update_booking_settings, update_profile


class ProfileView(BarberScopedMixin, APIView):
    """GET / PATCH /api/v1/barber/profile — профиль барбера и место работы."""

    shop_owner_area = "profile"
    shop_owner_read_only = True

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(ProfileSerializer(current_workspace(request)).data)

    def patch(self, request: Request) -> Response:
        workspace = current_workspace(request)
        serializer = ProfileSerializer(workspace, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_profile(request_user(request), workspace, dict(serializer.validated_data))
        return Response(ProfileSerializer(updated).data)


class MapPointView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/map-point {"link"} — точка из ссылки Яндекс Карт (D72). Сохраняет её форма профиля."""

    shop_owner_area = "profile"
    shop_owner_read_only = True

    permission_classes = [IsBarber]

    def post(self, request: Request) -> Response:
        serializer = MapLinkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        latitude, longitude = point_from_link(serializer.validated_data["link"])
        return Response({"latitude": str(latitude), "longitude": str(longitude)})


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


# --- Барбершоп: кабинет владельца (раздел 3.16) -----------------------------------------


class ShopSettingsSerializer(serializers.ModelSerializer):
    # без валидаторов модели: регистр и занятость проверяет clean_slug (как у барбера)
    slug = serializers.CharField(max_length=32, required=False)

    class Meta:
        model = Shop
        fields = ["slug", "display_name", "description", "address", "notify_summary", "notify_other_bookings"]

    def validate_slug(self, value: str) -> str:
        return clean_slug(value, shop=self.instance)

    def validate_display_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Укажите название")
        return value.strip()


class ShopView(BarberScopedMixin, APIView):
    """GET / PATCH /api/v1/barber/shop — шоп владельца: состав, ссылка, уведомления."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        return Response(shops.shop_payload(shops.owned_shop(request)))

    def patch(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        old_slug = shop.slug
        serializer = ShopSettingsSerializer(shop, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        remember_old_slug(old_slug, shop=shop)
        return Response(shops.shop_payload(shop))


class ShopPhotoView(BarberScopedMixin, APIView):
    """POST / DELETE /api/v1/barber/shop/photo — обложка страницы шопа или салона (D62)."""

    permission_classes = [IsBarber]
    parser_classes = [MultiPartParser]

    def post(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        replace_photo(shop.photo, serializer.validated_data["image"])
        return Response(shops.shop_payload(shop))

    def delete(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        replace_photo(shop.photo, None)
        return Response(shops.shop_payload(shop))


class ShopInviteView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/shop/invites — одноразовая ссылка для нового барбера шопа."""

    permission_classes = [IsBarber]

    def post(self, request: Request) -> Response:
        created = shops.invite_barber(request_user(request), shops.owned_shop(request))
        username = settings.TELEGRAM_BOT_USERNAME
        url = f"https://t.me/{username}?start={created.start_payload}" if username else created.start_payload
        return Response({"url": url, "expires_at": created.invite.expires_at}, status=status.HTTP_201_CREATED)


class ShopBarberRemoveView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/shop/barbers/<id>/remove — барбер уходит, история остаётся у шопа (D49)."""

    permission_classes = [IsBarber]

    def post(self, request: Request, workspace_id: UUID) -> Response:
        shop = shops.owned_shop(request)
        shops.remove_barber(request_user(request), shop, workspace_id)
        return Response(shops.shop_payload(shop))
