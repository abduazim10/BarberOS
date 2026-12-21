"""API клиентов для барбера: база, ручные клиенты, ссылка привязки, блокировка."""

from __future__ import annotations

from uuid import UUID

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import DefaultPagination
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces import shops
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace
from apps.workspaces.models import Workspace

from . import broadcasts
from .export import SHOP_LIST_LIMIT, client_rows, send_clients_export
from .manual import create_manual_client, issue_link, set_blocked, unlink_telegram
from .models import Broadcast, Client
from .serializers import BroadcastRequestSerializer, BroadcastSerializer, ClientSerializer, ManualClientSerializer


class ClientListView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/clients?q= — база клиентов (поиск по имени и телефону).
    POST — завести клиента вручную (имя, телефон по желанию)."""

    shop_owner_area = "clients"

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        clients = Client.objects.order_by("name")
        query = request.query_params.get("q", "").strip()
        if query:
            clients = clients.filter(Q(name__icontains=query) | Q(phone__icontains=query))
        paginator = DefaultPagination()
        page = paginator.paginate_queryset(clients, request, view=self)
        return paginator.get_paginated_response(ClientSerializer(page, many=True).data)

    def post(self, request: Request) -> Response:
        serializer = ManualClientSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        client = create_manual_client(request_user(request), **serializer.validated_data)
        return Response(ClientSerializer(client).data, status=status.HTTP_201_CREATED)


class ClientDetailView(BarberScopedMixin, APIView):
    """GET / PATCH /api/v1/barber/clients/<id> — имя и заметки."""

    shop_owner_area = "clients"
    shop_owner_read_only = True

    permission_classes = [IsBarber]

    def get(self, request: Request, client_id: UUID) -> Response:
        return Response(ClientSerializer(_client(client_id)).data)

    def patch(self, request: Request, client_id: UUID) -> Response:
        client = _client(client_id)
        serializer = ClientSerializer(client, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ClientLinkView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/clients/<id>/link — выдать новую ссылку для подключения к боту."""

    permission_classes = [IsBarber]

    def post(self, request: Request, client_id: UUID) -> Response:
        payload = issue_link(request_user(request), current_workspace(request), _client(client_id))
        url = (
            f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start={payload}" if settings.TELEGRAM_BOT_USERNAME else None
        )
        return Response({"start_payload": payload, "url": url}, status=status.HTTP_201_CREATED)


class ClientUnlinkView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/clients/<id>/unlink — отвязать Telegram от карточки."""

    permission_classes = [IsBarber]

    def post(self, request: Request, client_id: UUID) -> Response:
        return Response(ClientSerializer(unlink_telegram(request_user(request), _client(client_id))).data)


class ClientBlockView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/clients/<id>/block и /unblock."""

    permission_classes = [IsBarber]
    blocked = True

    def post(self, request: Request, client_id: UUID) -> Response:
        client = set_blocked(request_user(request), _client(client_id), self.blocked)
        return Response(ClientSerializer(client).data)


def _client(client_id: UUID) -> Client:
    return get_object_or_404(Client.objects.all(), pk=client_id)  # только клиенты этого барбера


class ClientExportView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/clients/export — своя база клиентов в Excel, файл приходит в чат с ботом."""

    permission_classes = [IsBarber]

    def post(self, request: Request) -> Response:
        workspace = current_workspace(request)
        count = send_clients_export(request_user(request), [workspace], name=workspace.slug, with_barber=False)
        return Response({"status": "sent", "clients": count}, status=status.HTTP_202_ACCEPTED)


def _shop_workspaces(request: Request) -> tuple[str, list[Workspace]]:
    shop = shops.owned_shop(request)
    # Ушедшие барберы тоже: их клиенты остаются в шопе (D49).
    return shop.slug, list(shop.workspaces.order_by("created_at"))


class ShopClientListView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/shop/clients?q= — база всего барбершопа для владельца, с именем барбера."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        _, workspaces = _shop_workspaces(request)
        rows = client_rows(workspaces)
        query = request.query_params.get("q", "").strip().lower()
        if query:
            rows = [row for row in rows if query in row["name"].lower() or query in row["phone"]]
        rows.sort(key=lambda row: row["name"].lower())
        return Response({"count": len(rows), "results": rows[:SHOP_LIST_LIMIT]})


class ShopClientExportView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/shop/clients/export — база всего шопа в Excel (колонка «Барбер»)."""

    permission_classes = [IsBarber]

    def post(self, request: Request) -> Response:
        slug, workspaces = _shop_workspaces(request)
        count = send_clients_export(request_user(request), workspaces, name=slug, with_barber=True)
        return Response({"status": "sent", "clients": count}, status=status.HTTP_202_ACCEPTED)


class BroadcastView(BarberScopedMixin, APIView):
    """GET / POST /api/v1/barber/broadcasts — рассылка клиентам через бота (D59).

    POST {text, client_ids?}: без client_ids — всем клиентам с Telegram."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        workspace = current_workspace(request)
        return Response(
            {
                "left_today": max(broadcasts.DAILY_LIMIT - broadcasts.sent_today(workspace), 0),
                "reachable": broadcasts.reachable(None).count(),
                "recent": BroadcastSerializer(Broadcast.objects.all()[:20], many=True).data,
            }
        )

    def post(self, request: Request) -> Response:
        serializer = BroadcastRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        broadcast = broadcasts.send(
            current_workspace(request), request_user(request), data["text"], data.get("client_ids")
        )
        return Response(BroadcastSerializer(broadcast).data, status=status.HTTP_201_CREATED)
