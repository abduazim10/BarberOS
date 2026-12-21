"""Рассылка барбера клиентам (D59): всем или выбранным, только тем, у кого есть Telegram,
не больше DAILY_LIMIT рассылок в день по часам барбера. Сообщения уходят через очередь уведомлений:
кто заблокировал бота, тому очередь ничего не отправит."""

from __future__ import annotations

import html
from datetime import datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.audit.services import record_event
from apps.bot.texts import t
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.notifications.models import NotificationKind
from apps.notifications.queue import enqueue
from apps.workspaces.models import Workspace

from .models import Broadcast, Client

DAILY_LIMIT = 2


def sent_today(workspace: Workspace) -> int:
    tz = ZoneInfo(workspace.timezone)
    midnight = datetime.combine(timezone.now().astimezone(tz).date(), time.min, tzinfo=tz)
    return Broadcast.objects.filter(created_at__gte=midnight).count()


def reachable(client_ids: list[UUID] | None):  # type: ignore[no-untyped-def]
    """Клиенты с Telegram, которых барбер не блокировал; None — все."""
    clients = Client.objects.filter(telegram_user__isnull=False, is_blocked=False)
    return clients if client_ids is None else clients.filter(pk__in=client_ids)


def send(workspace: Workspace, actor: TelegramUser, text: str, client_ids: list[UUID] | None) -> Broadcast:
    if sent_today(workspace) >= DAILY_LIMIT:
        raise DomainError("broadcast_limit", f"Не больше {DAILY_LIMIT} рассылок в день. Попробуйте завтра.", 429)
    clients = list(reachable(client_ids).select_related("telegram_user"))
    if not clients:
        raise DomainError("broadcast_no_recipients", "Некому отправить: у выбранных клиентов нет Telegram")
    broadcast = Broadcast.objects.create(text=text, recipients=len(clients), sent_by_telegram_id=actor.telegram_id)
    for client in clients:
        user = client.telegram_user
        assert user is not None  # noqa: S101 — отобраны клиенты с Telegram
        body = t("broadcast_message", user.language, name=html.escape(workspace.display_name), text=html.escape(text))
        enqueue(user, NotificationKind.BROADCAST, body, workspace_id=workspace.id)
    record_event(
        action="clients.broadcast_sent",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace.id,
        object_type="broadcast",
        object_id=str(broadcast.id),
        details={"recipients": len(clients), "selected": client_ids is not None, "text": text[:200]},
    )
    return broadcast
