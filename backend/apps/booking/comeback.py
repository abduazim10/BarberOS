"""«Пора подстричься?» — клиенту, который давно не приходил (D61).

Воркер зовёт send_comeback_reminders каждые 10 минут вместе с задачами подписок. Срок в неделях
задаёт барбер в правилах записи (0 — выключено). На один последний визит — одно сообщение.
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.bot.texts import t
from apps.core import tenant
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.queue import enqueue, web_app_button
from apps.workspaces.models import SALON_THEMES, BookingSettings, Workspace, WorkspaceStatus

from .models import SLOT_HOLDING_STATUSES, Appointment, AppointmentStatus

FIRST_HOUR, LAST_HOUR = 11, 20  # по часам барбера: ночью не пишем
# Пишем только в течение недели после срока: иначе при включении ушло бы письмо всей старой базе.
WINDOW = timedelta(days=7)


def send_comeback_reminders(now: datetime | None = None) -> int:
    now = now or timezone.now()
    if not settings.MINI_APP_URL:
        return 0  # без Mini App кнопке записи некуда вести
    sent = 0
    for workspace in Workspace.objects.filter(status=WorkspaceStatus.ACTIVE, owner__isnull=False):
        if FIRST_HOUR <= now.astimezone(ZoneInfo(workspace.timezone)).hour < LAST_HOUR:
            with tenant.tenant_context(workspace.id):
                sent += _remind_clients(workspace, now)
    return sent


def _remind_clients(workspace: Workspace, now: datetime) -> int:
    rules = BookingSettings.objects.first()
    if rules is None or not rules.comeback_weeks:
        return 0
    due = now - timedelta(weeks=rules.comeback_weeks)
    # Более поздняя запись — прошедшая, будущая или неявка — значит, звать клиента не нужно.
    later = Appointment.objects.filter(
        client_id=OuterRef("client_id"),
        start_at__gt=OuterRef("start_at"),
        status__in=[*SLOT_HOLDING_STATUSES, AppointmentStatus.NO_SHOW],
    )
    visits = Appointment.objects.filter(
        ~Exists(later),
        status=AppointmentStatus.COMPLETED,
        start_at__gt=due - WINDOW,
        start_at__lte=due,
        client__telegram_user__isnull=False,
        client__is_blocked=False,
    ).select_related("client__telegram_user")
    keys = {f"comeback:{visit.id}": visit for visit in visits}
    done = set(Notification.objects.filter(dedupe_key__in=keys).values_list("dedupe_key", flat=True))
    sent = 0
    for key, visit in keys.items():
        user = visit.client.telegram_user
        if key in done or user is None:
            continue
        params = {"mode": "client", "barber": workspace.slug, "theme": workspace.shown_theme}
        url = f"{settings.MINI_APP_URL}?{urlencode(params)}"
        created = enqueue(
            user,
            NotificationKind.COMEBACK,
            t(
                "comeback_salon" if workspace.theme in SALON_THEMES else "comeback",
                user.language,
                name=html.escape(workspace.display_name),
            ),
            buttons=[[web_app_button(t("btn_book", user.language), url)]],
            workspace_id=workspace.id,
            dedupe_key=key,
        )
        sent += 1 if created else 0
    return sent
