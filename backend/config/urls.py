from django.conf import settings
from django.urls import include, path

from apps.core.views import LiveView, QueueHealthView, ReadyView

urlpatterns = [
    path("health/live", LiveView.as_view(), name="health-live"),
    path("health/ready", ReadyView.as_view(), name="health-ready"),
    path("health/queue", QueueHealthView.as_view(), name="health-queue"),
    path("api/v1/auth/", include("apps.identity.urls")),
    # Кабинет барбера: профиль, фото, услуги, график, правила записи, клиенты, записи.
    path("api/v1/barber/", include("apps.workspaces.urls")),
    path("api/v1/barber/", include("apps.catalog.urls")),
    path("api/v1/barber/", include("apps.schedule.urls")),
    path("api/v1/barber/", include("apps.clients.urls")),
    path("api/v1/barber/", include("apps.booking.urls_barber")),
    path("api/v1/barber/", include("apps.finance.urls")),
    path("api/v1/barber/", include("apps.reviews.urls")),
    # Клиент в Mini App: карточка барбера, свободное время, запись, мои записи.
    path("api/v1/client/", include("apps.booking.urls_client")),
    # Админ-панель владельца платформы (раздел 3.10).
    path("api/v1/admin/", include("apps.adminpanel.urls")),
]

if settings.DEBUG:
    from django.conf.urls.static import static
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
    from rest_framework.permissions import AllowAny

    # Загруженные фото в режиме отладки отдаёт Django; в production — Nginx.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(permission_classes=[AllowAny]), name="schema"),
        path(
            "api/docs/",
            SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[AllowAny]),
            name="docs",
        ),
    ]

# Сайт — последним: главная и страницы мастеров /<адрес> не должны перехватывать /api/ и /health/.
urlpatterns += [path("", include("apps.web.urls"))]
