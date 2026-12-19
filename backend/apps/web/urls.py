from django.templatetags.static import static
from django.urls import path
from django.views.generic import RedirectView

from .views import BarberPageView, LandingView

# Подключаются последними в config/urls.py: /api/, /health/ и прочее срабатывают раньше.
urlpatterns = [
    path("", LandingView.as_view(), name="landing"),
    # Браузеры сами спрашивают /favicon.ico — отдаём знак BarberOS.
    path("favicon.ico", RedirectView.as_view(url=static("web/favicon.svg"), permanent=True)),
    path("<slug:slug>", BarberPageView.as_view(), name="barber-page"),
]
