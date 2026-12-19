"""Ежедневная сводка барбершопа владельцу (раздел 3.16, п. 8). Владелец может её выключить.

Воркер зовёт send_shop_summaries каждые 10 минут вместе с задачами подписок; после 09:00 по часам
шопа уходит одна сводка за вчера (dedupe_key на дату), если вчера что-то было или сегодня есть записи.
Утро, а не вечер: шопы работают допоздна, и визиты после вечерней сводки в неё бы не попали.
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.bot.texts import t
from apps.notifications.appointments import format_money
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.queue import enqueue
from apps.workspaces.models import Shop, WorkspaceStatus

from .shop_report import shop_report

SUMMARY_HOUR = 9


def send_shop_summaries(now: datetime | None = None) -> int:
    now = now or timezone.now()
    sent = 0
    for shop in Shop.objects.filter(notify_summary=True).select_related("owner"):
        owner_workspace = shop.workspaces.filter(owner_id=shop.owner_id).first()
        if owner_workspace is None or owner_workspace.status != WorkspaceStatus.ACTIVE:
            continue
        local = now.astimezone(ZoneInfo(owner_workspace.timezone))
        if local.hour < SUMMARY_HOUR:
            continue
        today = local.date()
        day = today - timedelta(days=1)
        dedupe_key = f"shop_summary:{shop.id}:{day}"
        if Notification.objects.filter(dedupe_key=dedupe_key).exists():
            continue  # уже отправлена — отчёт заново не считаем
        report = shop_report(shop, day, day)
        upcoming = shop_report(shop, today, today)["totals"]["appointments"]
        totals = report["totals"]
        if not (totals["appointments"] or upcoming or float(totals["income"]) or float(totals["expenses"])):
            continue  # пустой день — без сообщения
        owner = shop.owner
        lang = owner.language
        money = lambda value, lang=lang: format_money(value, lang)  # noqa: E731
        lines = [
            t("shop_summary_title", lang, shop=html.escape(shop.display_name), date=day.strftime("%d.%m.%Y")),
            t(
                "shop_summary_money",
                lang,
                income=money(totals["income"]),
                expenses=money(totals["expenses"]),
                profit=money(totals["profit"]),
            ),
            t(
                "shop_summary_counts",
                lang,
                completed=str(totals["completed"]),
                cancelled=str(totals["cancelled"]),
                no_show=str(totals["no_show"]),
            ),
            "",
            *[
                t(
                    "shop_summary_barber",
                    lang,
                    name=html.escape(row["display_name"]),
                    income=money(row["income"]),
                    completed=str(row["completed"]),
                    cancelled=str(row["cancelled"]),
                )
                for row in report["barbers"]
            ],
            "",
            t("shop_summary_today", lang, n=str(upcoming)),
        ]
        created = enqueue(
            owner,
            NotificationKind.SHOP_SUMMARY,
            "\n".join(lines),
            dedupe_key=dedupe_key,
        )
        sent += 1 if created else 0
    return sent
