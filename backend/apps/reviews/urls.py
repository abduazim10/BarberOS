from django.urls import path

from .views import BarberReviewsView

urlpatterns = [path("reviews", BarberReviewsView.as_view(), name="barber-reviews")]
