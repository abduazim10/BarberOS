from django.urls import path

from .views import TimeOffDetailView, TimeOffListView, WeekScheduleView

urlpatterns = [
    path("schedule", WeekScheduleView.as_view(), name="barber-schedule"),
    path("time-off", TimeOffListView.as_view(), name="barber-time-off"),
    path("time-off/<uuid:time_off_id>", TimeOffDetailView.as_view(), name="barber-time-off-item"),
]
