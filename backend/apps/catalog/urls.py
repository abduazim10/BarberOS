from django.urls import path

from .views import ServiceDetailView, ServiceListView

urlpatterns = [
    path("services", ServiceListView.as_view(), name="barber-services"),
    path("services/<uuid:service_id>", ServiceDetailView.as_view(), name="barber-service"),
]
