from django.urls import path

from .views import PromoDetailView, PromoListView, ServiceDetailView, ServiceListView, ServicePhotoView

urlpatterns = [
    path("services", ServiceListView.as_view(), name="barber-services"),
    path("services/<uuid:service_id>", ServiceDetailView.as_view(), name="barber-service"),
    path("services/<uuid:service_id>/photo", ServicePhotoView.as_view(), name="barber-service-photo"),
    path("promos", PromoListView.as_view(), name="barber-promos"),
    path("promos/<uuid:promo_id>", PromoDetailView.as_view(), name="barber-promo"),
]
