from django.urls import path

from .views import BookingSettingsView

urlpatterns = [
    path("booking-settings", BookingSettingsView.as_view(), name="barber-booking-settings"),
]
