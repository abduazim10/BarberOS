from django.urls import path

from .views_client import (
    BarberCardView,
    ClientAvailabilityView,
    ClientBookView,
    MyAppointmentCancelView,
    MyAppointmentRescheduleView,
    MyAppointmentsView,
)

urlpatterns = [
    path("barbers/<str:slug>", BarberCardView.as_view(), name="client-barber"),
    path("barbers/<str:slug>/availability", ClientAvailabilityView.as_view(), name="client-availability"),
    path("barbers/<str:slug>/appointments", ClientBookView.as_view(), name="client-book"),
    path("appointments", MyAppointmentsView.as_view(), name="client-appointments"),
    path(
        "appointments/<uuid:appointment_id>/reschedule",
        MyAppointmentRescheduleView.as_view(),
        name="client-reschedule",
    ),
    path("appointments/<uuid:appointment_id>/cancel", MyAppointmentCancelView.as_view(), name="client-cancel"),
]
