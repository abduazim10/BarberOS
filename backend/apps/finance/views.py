"""API финансов кабинета барбера: метрики, операции, расходы (разделы 5.1 и 5.2)."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.authentication import request_user
from apps.identity.permissions import IsBarber
from apps.workspaces import shops
from apps.workspaces.barber_api import BarberScopedMixin, current_workspace
from apps.workspaces.models import Shop, Workspace

from . import salaries
from .analytics import compute
from .models import Expense, ExpenseCategory, MoneyEntry, ShopExpense
from .serializers import ExpenseSerializer, PaySettingsSerializer, PeriodSerializer, ShopExpenseSerializer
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


def _shop_barber(request: Request, workspace_id: UUID) -> tuple[Shop, Workspace]:
    """Мастер своего шопа, кроме самого владельца: себе зарплату владелец не начисляет."""
    shop = shops.owned_shop(request)
    barber = get_object_or_404(Workspace, pk=workspace_id, shop=shop)
    if barber.owner_id is not None and barber.owner_id == shop.owner_id:
        raise DomainError("owner_has_no_salary", "Себе зарплату владелец не начисляет", http_status=400)
    return shop, barber


class ShopBarberPayView(BarberScopedMixin, APIView):
    """PUT /api/v1/barber/shop/barbers/<id>/pay — процент или ставка мастера (D57)."""

    permission_classes = [IsBarber]

    def put(self, request: Request, workspace_id: UUID) -> Response:
        shop, barber = _shop_barber(request, workspace_id)
        serializer = PaySettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        before = {"pay_type": barber.pay_type, "pay_value": barber.pay_value}
        barber.pay_type = serializer.validated_data["pay_type"]
        barber.pay_value = serializer.validated_data["pay_value"]
        barber.save(update_fields=["pay_type", "pay_value", "updated_at"])
        record_event(
            action="shop.barber_pay_changed",
            actor_telegram_id=request_user(request).telegram_id,
            workspace_id=barber.id,
            object_type="shop",
            object_id=str(shop.id),
            details={"before": before, "after": serializer.validated_data},
        )
        return Response({"pay_type": barber.pay_type, "pay_value": str(barber.pay_value)})


class ShopPayoutView(BarberScopedMixin, APIView):
    """POST /api/v1/barber/shop/barbers/<id>/payout?date_from=&date_to= — «выплачено» (D57).

    Сумма — всё, что осталось к выплате за период. Выплата становится расходом шопа (категория
    «Зарплата») в последний день периода, а если он ещё не наступил — сегодня."""

    permission_classes = [IsBarber]

    def post(self, request: Request, workspace_id: UUID) -> Response:
        shop, barber = _shop_barber(request, workspace_id)
        first_day, last_day = _period(request)
        with tenant.tenant_context(barber.id):
            data = compute(barber, first_day, last_day)
        revenue = Decimal(data["income"]) - Decimal(data["refunds"]["amount"])
        due = Decimal(salaries.pay_row(barber, revenue, first_day, last_day)["due"])
        if due <= 0:
            raise DomainError("nothing_due", "За этот период выплачивать нечего", http_status=400)
        today = datetime.now(ZoneInfo(barber.timezone)).date()
        expense = ShopExpense.objects.create(
            shop=shop,
            barber=barber,
            amount=due,
            category=ExpenseCategory.SALARY,
            occurred_on=min(today, last_day),
            comment=f"{barber.display_name}: {first_day:%d.%m}–{last_day:%d.%m.%Y}",
        )
        _audit_shop(request, expense, "shop_expense.salary_paid")
        return Response(ShopExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)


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
