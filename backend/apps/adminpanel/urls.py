from django.urls import path

from .views import (
    AuditListView,
    BarberActionView,
    BarberDetailView,
    BarberListView,
    BarberServiceView,
    InviteListView,
    PlanDetailView,
    PlanListView,
)

urlpatterns = [
    path("barbers", BarberListView.as_view(), name="admin-barbers"),
    path("barbers/<uuid:workspace_id>", BarberDetailView.as_view(), name="admin-barber"),
    path("barbers/<uuid:workspace_id>/services/<uuid:service_id>", BarberServiceView.as_view(), name="admin-service"),
    path("barbers/<uuid:workspace_id>/<str:action>", BarberActionView.as_view(), name="admin-barber-action"),
    path("invites", InviteListView.as_view(), name="admin-invites"),
    path("plans", PlanListView.as_view(), name="admin-plans"),
    path("plans/<str:code>", PlanDetailView.as_view(), name="admin-plan"),
    path("audit", AuditListView.as_view(), name="admin-audit"),
]
