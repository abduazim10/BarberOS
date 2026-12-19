"""API финансов кабинета барбера: метрики, операции, расходы (разделы 5.1 и 5.2)."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces import shops
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace

from .analytics import compute
from .models import Expense, MoneyEntry, ShopExpense
from .serializers import ExpenseSerializer, PeriodSerializer, ShopExpenseSerializer
from .shop_report import shop_report

OPERATIONS_LIMIT = 300


def _period(request: Request) -> tuple[Any, Any]:
    serializer = PeriodSerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data["date_from"], serializer.validated_data["date_to"]


class AnalyticsView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/analytics?date_from=&date_to= — деньги и метрики за период."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        first_day, last_day = _period(request)
        return Response(compute(current_workspace(request), first_day, last_day))


class OperationsView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/operations?date_from=&date_to= — денежные операции и расходы за период."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        first_day, last_day = _period(request)
        tz = ZoneInfo(current_workspace(request).timezone)
        start = datetime.combine(first_day, time.min, tzinfo=tz)
        end = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=tz)
        operations: list[dict[str, Any]] = [
            {
                "id": str(entry.id),
                "type": entry.kind,
                "method": entry.method,
                "amount": str(entry.amount),
                "at": entry.occurred_at.astimezone(tz).isoformat(),
                "client": entry.appointment.client.name if entry.appointment else "",
                "service": entry.appointment.service_name if entry.appointment else "",
                "appointment_id": str(entry.appointment_id) if entry.appointment_id else None,
            }
            for entry in MoneyEntry.objects.filter(occurred_at__gte=start, occurred_at__lt=end).select_related(
                "appointment__client"
            )[:OPERATIONS_LIMIT]
        ]
        operations += [
            {
                "id": str(expense.id),
                "type": "expense",
                "category": expense.category,
                "amount": str(expense.amount),
                "at": expense.occurred_on.isoformat(),
                "comment": expense.comment,
            }
            for expense in Expense.objects.filter(occurred_on__gte=first_day, occurred_on__lte=last_day)[
                :OPERATIONS_LIMIT
            ]
        ]
        operations.sort(key=lambda item: item["at"], reverse=True)
        return Response(operations[:OPERATIONS_LIMIT])


class ExpenseListView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/expenses — добавить расход."""

    permission_classes = [IsBarber]

    def post(self, request: Request) -> Response:
        serializer = ExpenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expense = serializer.save()
        _audit(request, expense, "expense.created")
        return Response(ExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)


class ExpenseDetailView(BarberScopedMixin, APIView):
    """DELETE /api/v1/barber/expenses/<id> — удалить расход (ошибочно внесённый)."""

    permission_classes = [IsBarber]

    def delete(self, request: Request, expense_id: UUID) -> Response:
        expense = get_object_or_404(Expense.objects.all(), pk=expense_id)  # чужой ID → 404
        _audit(request, expense, "expense.deleted")
        expense.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ShopAnalyticsView(BarberScopedMixin, APIView):
    """GET /api/v1/barber/shop/analytics?date_from=&date_to= — сводка шопа для владельца (3.16, п. 6)."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        first_day, last_day = _period(request)
        return Response(shop_report(shop, first_day, last_day))


class ShopExpenseListView(BarberScopedMixin, APIView):
    """GET (?date_from=&date_to=) / POST /api/v1/barber/shop/expenses — расходы шопа (аренда и т. п.)."""

    permission_classes = [IsBarber]

    def get(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        first_day, last_day = _period(request)
        expenses = ShopExpense.objects.filter(shop=shop, occurred_on__gte=first_day, occurred_on__lte=last_day)
        return Response(ShopExpenseSerializer(expenses[:OPERATIONS_LIMIT], many=True).data)

    def post(self, request: Request) -> Response:
        shop = shops.owned_shop(request)
        serializer = ShopExpenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expense = serializer.save(shop=shop)
        _audit_shop(request, expense, "shop_expense.created")
        return Response(ShopExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)


class ShopExpenseDetailView(BarberScopedMixin, APIView):
    """DELETE /api/v1/barber/shop/expenses/<id>."""

    permission_classes = [IsBarber]

    def delete(self, request: Request, expense_id: UUID) -> Response:
        expense = get_object_or_404(ShopExpense, pk=expense_id, shop=shops.owned_shop(request))  # чужой ID → 404
        _audit_shop(request, expense, "shop_expense.deleted")
        expense.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def _audit_shop(request: Request, expense: ShopExpense, action: str) -> None:
    record_event(
        action=action,
        actor_telegram_id=request_user(request).telegram_id,
        object_type="shop",
        object_id=str(expense.shop_id),
        details={"amount": expense.amount, "category": expense.category, "occurred_on": expense.occurred_on},
    )


def _audit(request: Request, expense: Expense, action: str) -> None:
    record_event(
        action=action,
        actor_telegram_id=request_user(request).telegram_id,
        workspace_id=expense.workspace_id,
        object_type="expense",
        object_id=str(expense.id),
        details={"amount": expense.amount, "category": expense.category, "occurred_on": expense.occurred_on},
    )
