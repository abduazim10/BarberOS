from django.urls import path

from .views import (
    AnalyticsView,
    ExpenseDetailView,
    ExpenseListView,
    OperationsView,
    ShopAnalyticsView,
    ShopBarberPayView,
    ShopExpenseDetailView,
    ShopExpenseListView,
    ShopPayoutView,
)

urlpatterns = [
    path("analytics", AnalyticsView.as_view(), name="barber-analytics"),
    path("operations", OperationsView.as_view(), name="barber-operations"),
    path("expenses", ExpenseListView.as_view(), name="barber-expenses"),
    path("expenses/<uuid:expense_id>", ExpenseDetailView.as_view(), name="barber-expense"),
    path("shop/analytics", ShopAnalyticsView.as_view(), name="barber-shop-analytics"),
    path("shop/expenses", ShopExpenseListView.as_view(), name="barber-shop-expenses"),
    path("shop/expenses/<uuid:expense_id>", ShopExpenseDetailView.as_view(), name="barber-shop-expense"),
    path("shop/barbers/<uuid:workspace_id>/pay", ShopBarberPayView.as_view(), name="barber-shop-barber-pay"),
    path("shop/barbers/<uuid:workspace_id>/payout", ShopPayoutView.as_view(), name="barber-shop-barber-payout"),
]
