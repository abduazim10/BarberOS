from django.urls import path

from .views import ClientBlockView, ClientDetailView, ClientLinkView, ClientListView, ClientUnlinkView

urlpatterns = [
    path("clients", ClientListView.as_view(), name="barber-clients"),
    path("clients/<uuid:client_id>", ClientDetailView.as_view(), name="barber-client"),
    path("clients/<uuid:client_id>/link", ClientLinkView.as_view(), name="barber-client-link"),
    path("clients/<uuid:client_id>/unlink", ClientUnlinkView.as_view(), name="barber-client-unlink"),
    path("clients/<uuid:client_id>/block", ClientBlockView.as_view(blocked=True), name="barber-client-block"),
    path("clients/<uuid:client_id>/unblock", ClientBlockView.as_view(blocked=False), name="barber-client-unblock"),
]
