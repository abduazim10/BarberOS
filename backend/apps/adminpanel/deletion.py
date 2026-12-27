"""Удаление данных одного барбера (раздел 3.11, решение D33).

Удаляется всё, что принадлежит кабинету: клиенты барбера, записи, деньги, расходы, услуги,
график, фото (вместе с файлами), уведомления и сам кабинет.
Остаются:
- Telegram-профили людей — они могут быть клиентами других барберов;
- журнал действий — в нём только ID и действия, это защита в спорных случаях.
"""

from __future__ import annotations

from django.db import transaction

from apps.booking.models import Appointment, AppointmentEvent
from apps.catalog.models import Service
from apps.clients.models import Client
from apps.core import tenant
from apps.finance.models import Expense, MoneyEntry
from apps.notifications.models import Notification
from apps.reviews.models import Review
from apps.schedule.models import TimeOff, WorkPattern
from apps.workspaces.models import BookingSettings, Workspace, WorkspacePhoto


@transaction.atomic
def delete_workspace_data(workspace: Workspace) -> dict[str, int]:
    """Удалить кабинет и все его данные. Возвращает, сколько строк каждого вида удалено."""
    counts: dict[str, int] = {}
    with tenant.tenant_context(workspace.id):
        photos = [photo.image for photo in WorkspacePhoto.objects.all()]
        photos += [service.photo for service in Service.objects.exclude(photo="")]
        # Порядок важен: сначала то, что ссылается на другие таблицы с защитой от удаления.
        for name, queryset in (
            ("money", MoneyEntry.objects.all()),
            ("expenses", Expense.objects.all()),
            ("reviews", Review.objects.all()),
            ("appointment_events", AppointmentEvent.objects.all()),
            ("appointments", Appointment.objects.all()),
            ("clients", Client.objects.all()),
            ("services", Service.objects.all()),
            ("work_patterns", WorkPattern.objects.all()),
            ("time_off", TimeOff.objects.all()),
            ("photos", WorkspacePhoto.objects.all()),
            ("booking_settings", BookingSettings.objects.all()),
        ):
            counts[name] = queryset.delete()[0]
    counts["notifications"] = Notification.objects.filter(workspace_id=workspace.id).delete()[0]
    workspace.delete()
    # Файлы удаляем после строк: если транзакция откатится, файлы ещё будут на месте
    # (лишний файл безопаснее, чем фото без файла).
    transaction.on_commit(lambda: [photo.storage.delete(photo.name) for photo in photos])
    return counts
