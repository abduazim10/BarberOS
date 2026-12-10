from django.urls import path

from .views_barber import (
    BarberAppointmentListView,
    BarberAttendanceView,
    BarberAvailabilityView,
    BarberCancelView,
    BarberPaymentDecisionView,
    BarberRefundView,
    BarberRescheduleView,
    ClientHistoryView,
)

urlpatterns = [
    path("availability", BarberAvailabilityView.as_view(), name="barber-availability"),
    path("appointments", BarberAppointmentListView.as_view(), name="barber-appointments"),
    path("appointments/<uuid:appointment_id>/reschedule", BarberRescheduleView.as_view(), name="barber-reschedule"),
    path("appointments/<uuid:appointment_id>/cancel", BarberCancelView.as_view(), name="barber-cancel"),
    path("appointments/<uuid:appointment_id>/attendance", BarberAttendanceView.as_view(), name="barber-attendance"),
    path("appointments/<uuid:appointment_id>/payment", BarberPaymentDecisionView.as_view(), name="barber-payment"),
    path("appointments/<uuid:appointment_id>/refund", BarberRefundView.as_view(), name="barber-refund"),
    path("clients/<uuid:client_id>/appointments", ClientHistoryView.as_view(), name="barber-client-history"),
]
