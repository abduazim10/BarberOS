"""Сводка барбершопа для владельца (раздел 3.16, п. 6).

Метрики каждого барбера считает тот же compute(), что и его собственный раздел «Финансы»,
внутри его контекста изоляции; здесь они только складываются. Барберы, ушедшие из шопа,
остаются в отчёте: их история принадлежит шопу (D49).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Sum

from apps.core import tenant
from apps.workspaces import link_stats
from apps.workspaces.models import Shop

from . import salaries
from .analytics import compute
from .models import ShopExpense

ZERO = Decimal("0")


def shop_report(shop: Shop, first_day: date, last_day: date) -> dict[str, Any]:
    barbers: list[dict[str, Any]] = []
    for workspace in shop.workspaces.order_by("created_at"):
        with tenant.tenant_context(workspace.id):
            data = compute(workspace, first_day, last_day)
        counts = data["appointments"]
        left = workspace.owner_id is None
        if left and counts["total"] == 0 and Decimal(data["income"]) == 0:
            continue  # ушедший барбер без событий в периоде только мешает таблице
        barbers.append(
            {
                "workspace_id": str(workspace.id),
                "display_name": workspace.display_name,
                "slug": workspace.slug,
                "is_owner": workspace.owner_id == shop.owner_id,
                "left": left,
                "income": data["income"],
                "refunds": data["refunds"]["amount"],
                "expenses": data["expenses"],
                "profit": data["profit"],
                "appointments": counts["total"],
                "completed": counts["completed"],
                "no_show": counts["no_show"],
                "cancelled": counts["cancelled_by_client"] + counts["cancelled_by_barber"],
                "clients": data["clients"]["new"] + data["clients"]["returning"],
                "average_check": data["average_check"],
                "link": data["link"],
                "pay": None
                if workspace.owner_id == shop.owner_id
                else salaries.pay_row(
                    workspace, Decimal(data["income"]) - Decimal(data["refunds"]["amount"]), first_day, last_day
                ),
            }
        )

    shop_expenses = (
        ShopExpense.objects.filter(shop=shop, occurred_on__gte=first_day, occurred_on__lte=last_day).aggregate(
            total=Sum("amount")
        )["total"]
        or ZERO
    )
    income = _sum(barbers, "income")
    refunds = _sum(barbers, "refunds")
    barber_expenses = _sum(barbers, "expenses")
    return {
        "period": {"date_from": first_day.isoformat(), "date_to": last_day.isoformat()},
        "totals": {
            "income": _money(income),
            "refunds": _money(refunds),
            "barber_expenses": _money(barber_expenses),
            "shop_expenses": _money(shop_expenses),
            "expenses": _money(barber_expenses + shop_expenses),
            "profit": _money(income - refunds - barber_expenses - shop_expenses),
            "appointments": sum(row["appointments"] for row in barbers),
            "completed": sum(row["completed"] for row in barbers),
            "cancelled": sum(row["cancelled"] for row in barbers),
            "no_show": sum(row["no_show"] for row in barbers),
            "clients": sum(row["clients"] for row in barbers),
            "salaries_due": _money(sum((Decimal(row["pay"]["due"]) for row in barbers if row["pay"]), ZERO)),
        },
        "leaders": {
            "clients": _leader(barbers, lambda row: row["clients"]),
            "income": _leader(barbers, lambda row: Decimal(row["income"])),
            "cancelled": _leader(barbers, lambda row: row["cancelled"]),
        },
        "barbers": barbers,
        "shop_link": link_stats.counts(first_day, last_day, shop=shop),
    }


def _sum(rows: list[dict[str, Any]], key: str) -> Decimal:
    return sum((Decimal(row[key]) for row in rows), ZERO)


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


def _leader(rows: list[dict[str, Any]], key: Any) -> str | None:
    """workspace_id лидера; None — если у всех ноль (лидера нет)."""
    best = max(rows, key=key, default=None)
    return best["workspace_id"] if best is not None and key(best) > 0 else None
