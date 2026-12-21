from django.urls import path

from .views import (
    BroadcastView,
    ClientBlockView,
    ClientDetailView,
    ClientExportView,
    ClientLinkView,
    ClientListView,
    ClientUnlinkView,
    ShopClientExportView,
    ShopClientListView,
)

urlpatterns = [
    path("clients", ClientListView.as_view(), name="barber-clients"),
    path("broadcasts", BroadcastView.as_view(), name="barber-broadcasts"),
    path("clients/export", ClientExportView.as_view(), name="barber-clients-export"),
    path("shop/clients", ShopClientListView.as_view(), name="barber-shop-clients"),
    path("shop/clients/export", ShopClientExportView.as_view(), name="barber-shop-clients-export"),
    path("clients/<uuid:client_id>", ClientDetailView.as_view(), name="barber-client"),
    path("clients/<uuid:client_id>/link", ClientLinkView.as_view(), name="barber-client-link"),
    path("clients/<uuid:client_id>/unlink", ClientUnlinkView.as_view(), name="barber-client-unlink"),
    path("clients/<uuid:client_id>/block", ClientBlockView.as_view(blocked=True), name="barber-client-block"),
    path("clients/<uuid:client_id>/unblock", ClientBlockView.as_view(blocked=False), name="barber-client-unblock"),
]
