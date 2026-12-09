from django.urls import path

from .views import BookingSettingsView, PhotoDetailView, PhotoListView, ProfileView

urlpatterns = [
    path("profile", ProfileView.as_view(), name="barber-profile"),
    path("photos", PhotoListView.as_view(), name="barber-photos"),
    path("photos/<uuid:photo_id>", PhotoDetailView.as_view(), name="barber-photo"),
    path("booking-settings", BookingSettingsView.as_view(), name="barber-booking-settings"),
]
