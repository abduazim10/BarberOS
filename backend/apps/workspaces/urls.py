from django.urls import path

from .views import (
    BookingSettingsView,
    MapPointView,
    PhotoDetailView,
    PhotoListView,
    ProfileView,
    ShopBarberRemoveView,
    ShopInviteView,
    ShopPhotoView,
    ShopView,
)

urlpatterns = [
    path("profile", ProfileView.as_view(), name="barber-profile"),
    path("map-point", MapPointView.as_view(), name="barber-map-point"),
    path("photos", PhotoListView.as_view(), name="barber-photos"),
    path("photos/<uuid:photo_id>", PhotoDetailView.as_view(), name="barber-photo"),
    path("booking-settings", BookingSettingsView.as_view(), name="barber-booking-settings"),
    path("shop", ShopView.as_view(), name="barber-shop"),
    path("shop/photo", ShopPhotoView.as_view(), name="barber-shop-photo"),
    path("shop/invites", ShopInviteView.as_view(), name="barber-shop-invites"),
    path("shop/barbers/<uuid:workspace_id>/remove", ShopBarberRemoveView.as_view(), name="barber-shop-remove"),
]
