"""API админ-панели: /api/v1/admin/... Доступ — только ADMIN_TELEGRAM_IDS с админской сессией (30 минут)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.catalog.models import Service
from apps.catalog.serializers import ServiceSerializer
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.core.pagination import DefaultPagination
from apps.identity.authentication import request_user
from apps.identity.permissions import IsPlatformAdmin
from apps.reviews.api import reviews_payload
from apps.reviews.models import Review
from apps.reviews.services import set_hidden
from apps.workspaces import shops
from apps.workspaces.invites import InviteError, create_invite
from apps.workspaces.models import TEAM_INVITES, Invite, InviteKind, Plan, PlanCode, Shop, Workspace, WorkspaceStatus

from . import subscriptions
from .export import send_export
from .models import ConfirmAction


class AdminView(APIView):
    permission_classes = [IsPlatformAdmin]


# --- Сериализаторы ------------------------------------------------------------------------


class BarberSerializer(serializers.ModelSerializer):
    owner = serializers.SerializerMethodField()
    plan = serializers.SerializerMethodField()
    has_card = serializers.SerializerMethodField()
    shop = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = [
            "id",
            "slug",
            "display_name",
            "owner",
            "status",
            "plan",
            "active_until",
            "stopped_at",
            "created_at",
            "payment_window_min",
            "has_card",
            "shop",
            "timezone",
        ]

    def get_owner(self, workspace: Workspace) -> dict[str, Any] | None:
        owner = workspace.owner
        if owner is None:
            return None  # барбер ушёл из шопа (D49)
        return {
            "telegram_id": owner.telegram_id,
            "name": owner.full_name,
            "username": owner.username,
            "phone": owner.phone,
        }

    def get_plan(self, workspace: Workspace) -> str | None:
        return workspace.plan.code if workspace.plan else None

    def get_shop(self, workspace: Workspace) -> dict[str, Any] | None:
        shop = workspace.shop
        if shop is None:
            return None
        return {
            "id": str(shop.id),
            "slug": shop.slug,
            "name": shop.display_name,
            "max_barbers": shop.max_barbers,
            "is_owner": workspace.is_shop_owner,
        }

    def get_has_card(self, workspace: Workspace) -> bool:
        return bool(workspace.card_number)


class ActivateSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=PlanCode.values)
    active_until = serializers.DateField()


class ExtendSerializer(serializers.Serializer):
    months = serializers.IntegerField(min_value=1, max_value=24, required=False)
    until = serializers.DateField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if bool(attrs.get("months")) == bool(attrs.get("until")):
            raise serializers.ValidationError("Укажите либо число месяцев, либо дату")
        return attrs


class PlanChangeSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=PlanCode.values)


class PaymentWindowSerializer(serializers.Serializer):
    minutes = serializers.IntegerField()


class ResumeSerializer(serializers.Serializer):
    active_until = serializers.DateField()


class ReviewHideSerializer(serializers.Serializer):
    hidden = serializers.BooleanField()


class InviteCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=InviteKind.choices, default=InviteKind.BARBER)
    max_barbers = serializers.IntegerField(min_value=1, max_value=100, required=False)
    shop_id = serializers.UUIDField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["kind"] in TEAM_INVITES and not attrs.get("max_barbers"):
            raise serializers.ValidationError({"max_barbers": "Укажите, сколько мастеров может быть в команде"})
        if attrs["kind"] in TEAM_INVITES and attrs.get("shop_id"):
            raise serializers.ValidationError({"shop_id": "Новая команда создаётся без ссылки на существующую"})
        return attrs


class ShopSettingsSerializer(serializers.Serializer):
    max_barbers = serializers.IntegerField(min_value=1, max_value=100)


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["code", "name", "price", "has_prepayment"]
        read_only_fields = ["code", "has_prepayment"]


# --- Барберы --------------------------------------------------------------------------------


def _barber(workspace_id: UUID) -> Workspace:
    return get_object_or_404(Workspace.objects.select_related("owner", "plan", "shop"), pk=workspace_id)


class BarberListView(AdminView):
    """GET /api/v1/admin/barbers?status= — все барберы платформы."""

    def get(self, request: Request) -> Response:
        barbers = Workspace.objects.select_related("owner", "plan", "shop").order_by(
            "status", "active_until", "display_name"
        )
        wanted = request.query_params.get("status")
        if wanted in WorkspaceStatus.values:
            barbers = barbers.filter(status=wanted)
        return Response(BarberSerializer(barbers, many=True).data)


class BarberDetailView(AdminView):
    """GET /api/v1/admin/barbers/<id> — карточка барбера с его услугами."""

    def get(self, request: Request, workspace_id: UUID) -> Response:
        workspace = _barber(workspace_id)
        with tenant.tenant_context(workspace.id):
            services = ServiceSerializer(Service.objects.filter(archived_at__isnull=True), many=True).data
        return Response({**BarberSerializer(workspace).data, "services": services})


class BarberActionView(AdminView):
    """POST /api/v1/admin/barbers/<id>/<действие>.

    activate, extend, plan, payment-window, resume — сразу;
    stop, delete — только после подтверждения кнопкой в чате бота (ответ 202);
    export — бот присылает админу Excel-файл.
    """

    def post(self, request: Request, workspace_id: UUID, action: str) -> Response:
        admin = request_user(request)
        workspace = _barber(workspace_id)
        data: dict[str, Any] = request.data if isinstance(request.data, dict) else {}

        if action == "activate":
            values = _valid(ActivateSerializer, data)
            workspace = subscriptions.activate(admin, workspace, values["plan"], values["active_until"])
        elif action == "extend":
            values = _valid(ExtendSerializer, data)
            workspace = subscriptions.extend(admin, workspace, months=values.get("months"), until=values.get("until"))
        elif action == "plan":
            workspace = subscriptions.change_plan(admin, workspace, _valid(PlanChangeSerializer, data)["plan"])
        elif action == "payment-window":
            workspace = subscriptions.set_payment_window(
                admin, workspace, _valid(PaymentWindowSerializer, data)["minutes"]
            )
        elif action == "resume":
            workspace = subscriptions.resume(admin, workspace, _valid(ResumeSerializer, data)["active_until"])
        elif action in ("stop", "delete"):
            kind = ConfirmAction.STOP if action == "stop" else ConfirmAction.DELETE
            subscriptions.request_confirmation(admin, workspace, kind)
            return Response({"status": "confirmation_sent"}, status=status.HTTP_202_ACCEPTED)
        elif action == "export":
            send_export(admin, workspace)
            return Response({"status": "sent"}, status=status.HTTP_202_ACCEPTED)
        elif action == "leave-shop":
            if workspace.shop is None:
                raise DomainError("not_in_shop", "Мастер не состоит в салоне")
            workspace = shops.remove_barber(admin, workspace.shop, workspace.id)
        else:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(BarberSerializer(_barber(workspace.id)).data)


class BarberReviewsView(AdminView):
    """GET /api/v1/admin/barbers/<id>/reviews — отзывы барбера, включая скрытые."""

    def get(self, request: Request, workspace_id: UUID) -> Response:
        workspace = _barber(workspace_id)
        with tenant.tenant_context(workspace.id):
            return Response(reviews_payload(workspace, for_admin=True))


class BarberReviewHideView(AdminView):
    """POST /api/v1/admin/barbers/<id>/reviews/<review_id> {"hidden": true|false} — скрыть
    отзыв (например, с оскорблениями) или вернуть. Скрытый не учитывается в рейтинге (D40)."""

    def post(self, request: Request, workspace_id: UUID, review_id: UUID) -> Response:
        workspace = _barber(workspace_id)
        values = _valid(ReviewHideSerializer, request.data if isinstance(request.data, dict) else {})
        with tenant.tenant_context(workspace.id):
            review = get_object_or_404(Review.objects.all(), pk=review_id)
            set_hidden(review, hidden=values["hidden"], admin_telegram_id=request_user(request).telegram_id)
            return Response(reviews_payload(workspace, for_admin=True))


class BarberServiceView(AdminView):
    """PATCH /api/v1/admin/barbers/<id>/services/<service_id> — правила предоплаты услуги (раздел 3.5, п. 1)."""

    def patch(self, request: Request, workspace_id: UUID, service_id: UUID) -> Response:
        workspace = _barber(workspace_id)
        data: dict[str, Any] = request.data if isinstance(request.data, dict) else {}
        # Админ меняет только правила предоплаты; остальное в услуге — дело барбера.
        allowed = {key: data[key] for key in ("prepayment_type", "prepayment_value") if key in data}
        with tenant.tenant_context(workspace.id):
            service = get_object_or_404(Service.objects.filter(archived_at__isnull=True), pk=service_id)
            serializer = ServiceSerializer(service, data=allowed, partial=True)
            serializer.is_valid(raise_exception=True)
            before = {"prepayment_type": service.prepayment_type, "prepayment_value": service.prepayment_value}
            serializer.save()
        record_event(
            action="admin.service_prepayment_changed",
            actor_telegram_id=request_user(request).telegram_id,
            workspace_id=workspace.id,
            object_type="service",
            object_id=str(service.id),
            details={"before": before, "after": allowed},
        )
        return Response(serializer.data)


# --- Приглашения, тарифы, журнал ---------------------------------------------------------


class InviteListView(AdminView):
    """GET — последние приглашения; POST — новое одноразовое приглашение (ссылка показывается один раз)."""

    RECENT = 50

    def get(self, request: Request) -> Response:
        now = timezone.now()
        invites = Invite.objects.select_related("used_by", "workspace", "shop").order_by("-created_at")[: self.RECENT]
        return Response(
            [
                {
                    "id": str(invite.id),
                    "created_at": invite.created_at,
                    "expires_at": invite.expires_at,
                    "status": "used" if invite.used_at else "expired" if invite.expires_at <= now else "active",
                    "used_by": invite.used_by.full_name if invite.used_by else "",
                    "workspace_slug": invite.workspace.slug if invite.workspace else "",
                    "kind": invite.kind,
                    "shop": invite.shop.display_name if invite.shop else "",
                }
                for invite in invites
            ]
        )

    def post(self, request: Request) -> Response:
        values = _valid(InviteCreateSerializer, request.data if isinstance(request.data, dict) else {})
        shop = get_object_or_404(Shop, pk=values["shop_id"]) if values.get("shop_id") else None
        try:
            created = create_invite(
                request_user(request).telegram_id,
                kind=values["kind"],
                max_barbers=values.get("max_barbers"),
                shop=shop,
            )
        except InviteError as error:
            raise DomainError("shop_full", "В команде нет свободных мест") from error
        username = settings.TELEGRAM_BOT_USERNAME
        url = f"https://t.me/{username}?start={created.start_payload}" if username else created.start_payload
        return Response({"url": url, "expires_at": created.invite.expires_at}, status=status.HTTP_201_CREATED)


class ShopDetailView(AdminView):
    """GET — барбершоп и его барберы; PATCH — лимит барберов (D46)."""

    def get(self, request: Request, shop_id: UUID) -> Response:
        return Response(shops.shop_payload(get_object_or_404(Shop, pk=shop_id)))

    def patch(self, request: Request, shop_id: UUID) -> Response:
        shop = get_object_or_404(Shop, pk=shop_id)
        limit = _valid(ShopSettingsSerializer, request.data if isinstance(request.data, dict) else {})["max_barbers"]
        before = shop.max_barbers
        shop.max_barbers = limit
        shop.save(update_fields=["max_barbers", "updated_at"])
        record_event(
            action="admin.shop_limit_changed",
            actor_telegram_id=request_user(request).telegram_id,
            object_type="shop",
            object_id=str(shop.id),
            details={"before": before, "after": limit},
        )
        return Response(shops.shop_payload(shop))


class PlanListView(AdminView):
    def get(self, request: Request) -> Response:
        plans = sorted(
            Plan.objects.filter(has_prepayment=False),  # предоплату пока не продаём (D74)
            key=lambda plan: PlanCode.values.index(plan.code),
        )
        return Response(PlanSerializer(plans, many=True).data)


class PlanDetailView(AdminView):
    """PATCH /api/v1/admin/plans/<code> — цена тарифа (справочно: оплату подписки админ принимает сам)."""

    def patch(self, request: Request, code: str) -> Response:
        plan = get_object_or_404(Plan, code=code)
        before = plan.price
        serializer = PlanSerializer(plan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_event(
            action="admin.plan_price_changed",
            actor_telegram_id=request_user(request).telegram_id,
            object_type="plan",
            object_id=code,
            details={"before": before, "after": plan.price},
        )
        return Response(serializer.data)


class AuditListView(AdminView):
    """GET /api/v1/admin/audit — журнал действий админа и системы по подпискам, новые сверху."""

    def get(self, request: Request) -> Response:
        events = AuditEvent.objects.filter(action__regex=r"^(admin|system)\.").order_by("-created_at")
        paginator = DefaultPagination()
        page = paginator.paginate_queryset(events, request, view=self)
        return paginator.get_paginated_response(
            [
                {
                    "id": str(event.id),
                    "created_at": event.created_at,
                    "action": event.action,
                    "actor_telegram_id": event.actor_telegram_id,
                    "workspace_id": str(event.workspace_id) if event.workspace_id else None,
                    "details": event.details,
                }
                for event in page or []
            ]
        )


def _valid(serializer_class: type[serializers.Serializer], data: dict[str, Any]) -> dict[str, Any]:
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)
