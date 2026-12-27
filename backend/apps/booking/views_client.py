"""API для клиента в Mini App: карточка барбера, свободное время, запись, «мои записи».

Клиент входит через initData (как и все), а записываться может только с телефоном,
подтверждённым контактом Telegram (раздел 3.3).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.bot.payment_actions import start_waiting_for_receipt
from apps.catalog import promos
from apps.catalog.models import Service
from apps.catalog.services import active_services
from apps.clients.services import get_or_create_client_card
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.core.idempotency import run_idempotent
from apps.identity.authentication import request_user
from apps.identity.models import TelegramUser
from apps.notifications.appointments import receipt_requested
from apps.reviews.api import summary_payload
from apps.reviews.services import public_rating
from apps.workspaces import shops
from apps.workspaces.models import Theme, Workspace, WorkspacePhoto, WorkspaceStatus, shop_by_slug, workspace_by_slug

from .models import Appointment, Party
from .payments import ensure_can_pay, prepayment_for
from .serializers import (
    CancelSerializer,
    ClientCreateAppointmentSerializer,
    MyAppointmentSerializer,
    RescheduleSerializer,
    availability_payload,
    parse_days,
    parse_uuid,
)
from .services import cancel_appointment, client_free_starts, create_appointment, reschedule_appointment

MAX_CLIENT_AVAILABILITY_DAYS = 31  # месяц: в интерфейсе «Нюд» дата выбирается по календарю (D62)


class HasVerifiedPhone(permissions.BasePermission):
    """Вошёл через Telegram и подтвердил телефон контактом в боте."""

    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        if not isinstance(user, TelegramUser):
            return False
        if not user.has_verified_phone:
            raise DomainError("phone_required", "Поделитесь номером телефона в чате с ботом", 403)
        return True


def _bookable_barber(slug: str) -> Workspace:
    """Барбер, к которому сейчас можно записаться. Остальные для клиента не существуют (404)."""
    workspace = workspace_by_slug(slug, status=WorkspaceStatus.ACTIVE)
    if workspace is None:
        raise Http404
    return workspace


def _money_or_none(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


class BarberCardView(APIView):
    """GET /api/v1/client/barbers/<slug> — профиль, место, фото и услуги барбера."""

    permission_classes = [HasVerifiedPhone]

    def get(self, request: Request, slug: str) -> Response:
        workspace = _bookable_barber(slug)
        with tenant.tenant_context(workspace.id):
            photos = [photo.image.url for photo in WorkspacePhoto.objects.all()]
            today = datetime.now(ZoneInfo(workspace.timezone)).date()
            services = [
                {
                    "id": str(service.id),
                    "name": service.name,
                    "description": service.description,
                    "category": service.category,
                    "photo": service.photo.url if service.photo else None,
                    "price": str(service.price),
                    # Цена со скидкой без промокода на сегодня (D58); None — скидки нет.
                    "sale_price": _money_or_none(promos.sale_price(service, today)),
                    "duration_min": service.duration_min,
                    # Сумма предоплаты считается на сервере; None — предоплата не нужна
                    # (тариф 1, карта не указана или у услуги нет правила, раздел 3.5).
                    "prepayment_amount": _prepayment_text(workspace, service),
                }
                for service in active_services().filter(is_active=True)
            ]
        return Response(
            {
                "slug": workspace.slug,
                "theme": workspace.shown_theme,
                "display_name": workspace.display_name,
                "description": workspace.description,
                "place_description": workspace.place_description,
                "address": workspace.address,
                "latitude": workspace.latitude,
                "longitude": workspace.longitude,
                "timezone": workspace.timezone,
                "photos": photos,
                "services": services,
                # Средняя оценка — только когда оценок набралось достаточно (D40), иначе null.
                "rating": summary_payload(public_rating(workspace)),
            }
        )


class ShopCardView(APIView):
    """GET /api/v1/client/shops/<slug> — барбершоп и его барберы: свободнее — выше, у каждого «от X» (3.16)."""

    permission_classes = [HasVerifiedPhone]

    def get(self, request: Request, slug: str) -> Response:
        shop = shop_by_slug(slug)
        if shop is None or shops.shop_status(shop) != WorkspaceStatus.ACTIVE:
            raise Http404
        cards = shops.barber_cards(shop)
        owner = shops.owner_workspace(shop)
        return Response(
            {
                "theme": owner.shown_theme if owner else Theme.NIGHT,  # шоп выглядит как кабинет владельца (D62)
                "photo": shop.photo.url if shop.photo else None,
                "slug": shop.slug,
                "display_name": shop.display_name,
                "description": shop.description,
                "address": shop.address,
                "from_price": str(min(card.from_price for card in cards)) if cards else None,
                "barbers": [
                    {
                        "slug": card.workspace.slug,
                        "display_name": card.workspace.display_name,
                        "description": card.workspace.description,
                        "photo": card.photo,
                        "from_price": str(card.from_price),
                        "free_slots": card.free_slots,
                        "rating": summary_payload(card.rating),
                    }
                    for card in cards
                ],
            }
        )


def _prepayment_text(workspace: Workspace, service: Service) -> str | None:
    amount = prepayment_for(service) if workspace.has_prepayment else None
    return None if amount is None else str(amount)


class ClientAvailabilityView(APIView):
    """GET /api/v1/client/barbers/<slug>/availability?service_id=&date_from=&date_to= (до 31 дня)."""

    permission_classes = [HasVerifiedPhone]

    def get(self, request: Request, slug: str) -> Response:
        workspace = _bookable_barber(slug)
        days = parse_days(request.query_params, MAX_CLIENT_AVAILABILITY_DAYS)
        service_id = parse_uuid(request.query_params, "service_id")
        with tenant.tenant_context(workspace.id):
            service = get_object_or_404(active_services().filter(is_active=True), pk=service_id)
            starts = client_free_starts(workspace, service, days)
        return Response(availability_payload(workspace, starts))


class ClientBookView(APIView):
    """POST /api/v1/client/barbers/<slug>/appointments — записаться. Поддерживает Idempotency-Key."""

    permission_classes = [HasVerifiedPhone]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    def post(self, request: Request, slug: str) -> Response:
        user = request_user(request)
        return run_idempotent(request, f"client:{user.id}", lambda: self._book(request, user, slug))

    def _book(self, request: Request, user: TelegramUser, slug: str) -> Response:
        serializer = ClientCreateAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workspace = _bookable_barber(slug)
        if workspace.owner_id == user.id:
            raise DomainError("own_workspace", "Нельзя записаться к самому себе")
        client = get_or_create_client_card(workspace, user)
        if client.is_blocked:
            raise DomainError("client_blocked", "Запись к этому мастеру недоступна. Свяжитесь с мастером.", 403)
        with tenant.tenant_context(workspace.id):
            service = get_object_or_404(
                active_services().filter(is_active=True), pk=serializer.validated_data["service_id"]
            )
            appointment = create_appointment(
                workspace=workspace,
                client=client,
                service=service,
                start_at=serializer.validated_data["start_at"],
                by=Party.CLIENT,
                actor_telegram_id=user.telegram_id,
                promo_code=serializer.validated_data["promo_code"],
            )
        data = MyAppointmentSerializer(appointment, context={"workspaces": {workspace.id: workspace}}).data
        return Response(data, status=status.HTTP_201_CREATED)


class MyAppointmentsView(APIView):
    """GET /api/v1/client/appointments?when=upcoming|past — мои записи у всех барберов."""

    permission_classes = [HasVerifiedPhone]

    def get(self, request: Request) -> Response:
        user = request_user(request)
        now = timezone.now()
        with tenant.own_records_context(user.id):
            mine = Appointment.all_tenants.all()
            if request.query_params.get("when") == "past":
                mine = mine.filter(start_at__lt=now).order_by("-start_at")[:100]
            else:
                mine = mine.filter(start_at__gte=now).order_by("start_at")
            appointments = list(mine)
        workspaces = Workspace.objects.in_bulk({item.workspace_id for item in appointments})
        return Response(MyAppointmentSerializer(appointments, many=True, context={"workspaces": workspaces}).data)


class MyAppointmentRescheduleView(APIView):
    """POST /api/v1/client/appointments/<id>/reschedule — не позднее чем за 12 часов."""

    permission_classes = [HasVerifiedPhone]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = RescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request_user(request)
        workspace, appointment = _own_appointment(user, appointment_id)
        with tenant.tenant_context(workspace.id):
            updated = reschedule_appointment(
                appointment, serializer.validated_data["start_at"], by=Party.CLIENT, actor_telegram_id=user.telegram_id
            )
        return Response(MyAppointmentSerializer(updated, context={"workspaces": {workspace.id: workspace}}).data)


class MyAppointmentCancelView(APIView):
    """POST /api/v1/client/appointments/<id>/cancel — не позднее чем за 24 часа."""

    permission_classes = [HasVerifiedPhone]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request_user(request)
        workspace, appointment = _own_appointment(user, appointment_id)
        with tenant.tenant_context(workspace.id):
            updated = cancel_appointment(
                appointment,
                by=Party.CLIENT,
                reason=serializer.validated_data["reason"],
                actor_telegram_id=user.telegram_id,
            )
        return Response(MyAppointmentSerializer(updated, context={"workspaces": {workspace.id: workspace}}).data)


class MyAppointmentPaymentClaimView(APIView):
    """POST /api/v1/client/appointments/<id>/payment-claim — «Я оплатил» в Mini App.

    Статус пока не меняется (D21): бот попросит в чате чек, а «проверка оплаты» начнётся,
    когда чек придёт.
    """

    permission_classes = [HasVerifiedPhone]

    def post(self, request: Request, appointment_id: UUID) -> Response:
        user = request_user(request)
        workspace, appointment = _own_appointment(user, appointment_id)
        ensure_can_pay(appointment)
        start_waiting_for_receipt(user, appointment)
        with tenant.tenant_context(workspace.id):
            receipt_requested(appointment)
        return Response(MyAppointmentSerializer(appointment, context={"workspaces": {workspace.id: workspace}}).data)


def _own_appointment(user: TelegramUser, appointment_id: UUID) -> tuple[Workspace, Appointment]:
    """Запись этого клиента. Чужая или несуществующая — 404 (не раскрываем, что она есть)."""
    with tenant.own_records_context(user.id):
        workspace_id = Appointment.all_tenants.filter(pk=appointment_id).values_list("workspace_id", flat=True).first()
    if workspace_id is None:
        raise Http404
    workspace = Workspace.objects.get(pk=workspace_id)
    if workspace.status != WorkspaceStatus.ACTIVE:
        raise DomainError("barber_unavailable", "Запись к этому мастеру сейчас недоступна. Свяжитесь с мастером.")
    with tenant.tenant_context(workspace.id):
        appointment = Appointment.objects.select_related("client").get(pk=appointment_id)
        if appointment.client.telegram_user_id != user.id:
            raise Http404
    return workspace, appointment
