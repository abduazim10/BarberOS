from django.urls import path

from .views import LogoutView, MeView, TelegramLoginView

urlpatterns = [
    path("telegram", TelegramLoginView.as_view(), name="auth-telegram"),
    path("me", MeView.as_view(), name="auth-me"),
    path("logout", LogoutView.as_view(), name="auth-logout"),
]
