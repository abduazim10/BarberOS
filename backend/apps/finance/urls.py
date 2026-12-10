from django.urls import path

from .views import AnalyticsView, ExpenseDetailView, ExpenseListView, OperationsView

urlpatterns = [
    path("analytics", AnalyticsView.as_view(), name="barber-analytics"),
    path("operations", OperationsView.as_view(), name="barber-operations"),
    path("expenses", ExpenseListView.as_view(), name="barber-expenses"),
    path("expenses/<uuid:expense_id>", ExpenseDetailView.as_view(), name="barber-expense"),
]
