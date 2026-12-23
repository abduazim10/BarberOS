"""Плановые задачи подписок. Воркер (runworker) вызывает run_subscription_jobs раз в 10 минут.

1. Остановленные больше 14 дней назад → «ожидает удаления» (раздел 3.11). Сами данные
   не удаляются: это делает админ с подтверждением в боте.
2. Барберу — напоминания за 3 дня и за 1 день до конца подписки.
3. Админам — сводка в 09:00 по Ташкенту, если есть что сообщить (D30):
   кто заканчивается в ближайшие 3 дня, у кого срок уже истёк, а барбер не остановлен
   (остановка ручная, D29), кто в очереди на удаление.
4. Владельцам барбершопов — в 09:00 сводка за вчера (3.16, п. 8; finance/shop_summary.py).
5. Клиентам, которые давно не приходили, — «Пора подстричься?» (D61; booking/comeback.py).

Повторный запуск ничего не дублирует: у каждого сообщения свой ключ (dedupe_key).
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from apps.audit.services import record_event
from apps.booking.comeback import send_comeback_reminders
from apps.bot.texts import t
from apps.finance.shop_summary import send_shop_summaries
from apps.identity.models import TelegramUser
from apps.notifications.models import NotificationKind
from apps.notifications.queue import enqueue
from apps.workspaces.models import Workspace, WorkspaceStatus

DELETION_DELAY = timedelta(days=14)
REMINDER_WINDOWS = ((timedelta(days=3), "3d"), (timedelta(days=1), "1d"))
SUMMARY_TIMEZONE = ZoneInfo("Asia/Tashkent")
SUMMARY_HOUR = 9


def run_subscription_jobs(now: datetime | None = None) -> dict[str, int]:
    now = now or timezone.now()
    return {
        "queued_for_deletion": _move_to_deletion_queue(now),
        "reminders": _remind_barbers(now),
        "summaries": _send_admin_summary(now),
        "shop_summaries": send_shop_summaries(now),
        "comeback": send_comeback_reminders(now),
    }


def _move_to_deletion_queue(now: datetime) -> int:
    moved = 0
    stopped = Workspace.objects.filter(status=WorkspaceStatus.STOPPED, stopped_at__lte=now - DELETION_DELAY)
    # барбер ушёл из шопа (D49): кабинет без владельца хранит историю шопа — не удалять
    for workspace in stopped.exclude(shop__isnull=False, owner__isnull=True):
        workspace.status = WorkspaceStatus.PENDING_DELETION
        workspace.save(update_fields=["status", "updated_at"])
        record_event(
            action="system.queued_for_deletion",
            workspace_id=workspace.id,
            object_type="workspace",
            object_id=str(workspace.id),
            details={"slug": workspace.slug, "stopped_at": workspace.stopped_at},
        )
        moved += 1
    return moved


def _remind_barbers(now: datetime) -> int:
    """За 3 дня и за 1 день. Ключ включает дату окончания: после продления придут новые напоминания."""
    sent = 0
    for workspace in Workspace.objects.filter(
        status=WorkspaceStatus.ACTIVE, active_until__gt=now, active_until__lte=now + timedelta(days=3)
    ).select_related("owner"):
        if workspace.active_until is None:  # фильтр выше это исключает; проверка для типов
            continue
        left = workspace.active_until - now
        label = "1d" if left <= timedelta(days=1) else "3d"
        barber = workspace.owner
        if barber is None or (workspace.shop_id is not None and not workspace.is_shop_owner):
            continue  # о подписке шопа напоминаем только владельцу (3.16, п. 3)
        until = workspace.active_until.astimezone(ZoneInfo(workspace.timezone)).strftime("%d.%m.%Y")
        created = enqueue(
            barber,
            NotificationKind.SUBSCRIPTION_ENDING,
            t(f"sub_ending_{label}", barber.language, until=until),
            workspace_id=workspace.id,
            dedupe_key=f"sub_ending:{label}:{workspace.id}:{workspace.active_until.date()}",
        )
        sent += 1 if created else 0
    return sent


def _send_admin_summary(now: datetime) -> int:
    local = now.astimezone(SUMMARY_TIMEZONE)
    if local.hour < SUMMARY_HOUR:
        return 0
    active = Workspace.objects.filter(status=WorkspaceStatus.ACTIVE, active_until__isnull=False)
    ending = list(
        active.filter(active_until__gt=now, active_until__lte=now + timedelta(days=3)).order_by("active_until")
    )
    overdue = list(active.filter(active_until__lte=now).order_by("active_until"))
    deletion = list(Workspace.objects.filter(status=WorkspaceStatus.PENDING_DELETION).order_by("stopped_at"))
    if not (ending or overdue or deletion):
        return 0

    sent = 0
    for admin in TelegramUser.objects.filter(telegram_id__in=settings.ADMIN_TELEGRAM_IDS):
        lang = admin.language
        lines = [t("summary_title", lang, date=local.strftime("%d.%m.%Y"))]
        for key, items in (("summary_ending", ending), ("summary_overdue", overdue)):
            if items:
                lines.append(f"\n<b>{t(key, lang)}</b>")
                lines += [
                    f"• {html.escape(item.display_name)} (@{item.slug}) — {_date(item.active_until)}" for item in items
                ]
        if deletion:
            lines.append(f"\n<b>{t('summary_deletion', lang)}</b>")
            lines += [f"• {html.escape(item.display_name)} (@{item.slug})" for item in deletion]
        created = enqueue(
            admin,
            NotificationKind.ADMIN_SUMMARY,
            "\n".join(lines),
            dedupe_key=f"admin_summary:{admin.telegram_id}:{local.date()}",
        )
        sent += 1 if created else 0
    return sent


def _date(moment: datetime | None) -> str:
    return moment.astimezone(SUMMARY_TIMEZONE).strftime("%d.%m.%Y") if moment else "—"
