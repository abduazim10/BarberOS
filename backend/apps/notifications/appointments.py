"""Какие сообщения отправить при изменении записи (раздел 6 спецификации).

Вызывается из booking/services.py внутри той же транзакции, что и изменение записи.

| Событие             | Кому                     | Когда                     |
|---------------------|--------------------------|---------------------------|
| Новая запись        | барберу (если записал клиент), с кнопкой [Отменить] | сразу |
| Запись подтверждена | клиенту                  | сразу                     |
| Перенос, отмена     | другой стороне           | сразу                     |
| Напоминания         | клиенту                  | за 24 ч и за 2 ч          |
| «Клиент пришёл?»    | барберу                  | в конце услуги и через 12 ч |

Клиенту без Telegram (заведён барбером вручную) ничего не отправляется — enqueue это проверяет.
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apps.booking.models import Appointment, Party
from apps.bot import callbacks
from apps.bot.texts import t
from apps.identity.models import TelegramUser
from apps.workspaces.models import Workspace

from .models import NotificationKind
from .queue import callback_button, cancel_pending, enqueue

REMINDER_24H = timedelta(hours=24)
REMINDER_2H = timedelta(hours=2)
ATTENDANCE_REPEAT_AFTER = timedelta(hours=12)

# Отложенные сообщения, которые зависят от времени записи: при переносе их пересоздаём,
# при отмене — снимаем.
SCHEDULED_KINDS = [
    NotificationKind.REMINDER_24H,
    NotificationKind.REMINDER_2H,
    NotificationKind.ATTENDANCE,
    NotificationKind.ATTENDANCE_REPEAT,
]

WEEKDAYS = {
    "ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
    "uz": ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"],
}
MONTHS = {
    "ru": [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ],
    "uz": [
        "yanvar",
        "fevral",
        "mart",
        "aprel",
        "may",
        "iyun",
        "iyul",
        "avgust",
        "sentabr",
        "oktabr",
        "noyabr",
        "dekabr",
    ],
}


# --- События записи ------------------------------------------------------------------


def appointment_created(appointment: Appointment, workspace: Workspace, by: Party) -> None:
    barber, client_user = workspace.owner, appointment.client.telegram_user
    if by == Party.CLIENT:
        enqueue(
            barber,
            NotificationKind.NEW_APPOINTMENT,
            t("notify_new_appointment", barber.language, **_details(appointment, workspace, barber)),
            buttons=[
                [
                    callback_button(
                        t("btn_cancel_appointment", barber.language), callbacks.CANCEL_APPOINTMENT + str(appointment.id)
                    )
                ]
            ],
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )
    if client_user is not None:
        enqueue(
            client_user,
            NotificationKind.CONFIRMED,
            t("notify_confirmed", client_user.language, **_details(appointment, workspace, client_user)),
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )
    _schedule(appointment, workspace)


def appointment_rescheduled(appointment: Appointment, workspace: Workspace, old_start: datetime, by: Party) -> None:
    cancel_pending(appointment.id, SCHEDULED_KINDS)
    recipient = workspace.owner if by == Party.CLIENT else appointment.client.telegram_user
    if recipient is not None:
        key = "notify_rescheduled_by_client" if by == Party.CLIENT else "notify_rescheduled_by_barber"
        tz = ZoneInfo(workspace.timezone)
        old_end = old_start + (appointment.end_at - appointment.start_at)
        enqueue(
            recipient,
            NotificationKind.RESCHEDULED,
            t(
                key,
                recipient.language,
                **_details(appointment, workspace, recipient),
                old=format_when(old_start, old_end, tz, recipient.language),
            ),
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )
    _schedule(appointment, workspace)


def appointment_cancelled(appointment: Appointment, workspace: Workspace, by: Party) -> None:
    cancel_pending(appointment.id)
    recipient = workspace.owner if by == Party.CLIENT else appointment.client.telegram_user
    if recipient is None or by == Party.SYSTEM:
        return
    key = "notify_cancelled_by_client" if by == Party.CLIENT else "notify_cancelled_by_barber"
    enqueue(
        recipient,
        NotificationKind.CANCELLED,
        t(
            key,
            recipient.language,
            **_details(appointment, workspace, recipient),
            reason=html.escape(appointment.cancel_reason),
        ),
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def attendance_marked(appointment: Appointment) -> None:
    """Барбер ответил на «Клиент пришёл?» — повторный вопрос больше не нужен."""
    cancel_pending(appointment.id, [NotificationKind.ATTENDANCE, NotificationKind.ATTENDANCE_REPEAT])


# --- Отложенные сообщения -----------------------------------------------------------


def _schedule(appointment: Appointment, workspace: Workspace) -> None:
    """Напоминания клиенту и вопрос барберу «Клиент пришёл?» к текущему времени записи.

    В dedupe_key входит версия записи: после переноса появляются новые сообщения,
    а повторный вызов для той же версии дублей не создаёт.
    """
    client_user, barber = appointment.client.telegram_user, workspace.owner
    version = f"{appointment.id}:{appointment.version}"
    if client_user is not None:
        for kind, before, text_key in (
            (NotificationKind.REMINDER_24H, REMINDER_24H, "reminder_24h"),
            (NotificationKind.REMINDER_2H, REMINDER_2H, "reminder_2h"),
        ):
            enqueue(
                client_user,
                kind,
                t(text_key, client_user.language, **_details(appointment, workspace, client_user)),
                send_after=appointment.start_at - before,
                dedupe_key=f"{kind}:{version}",
                workspace_id=appointment.workspace_id,
                appointment_id=appointment.id,
            )
    question = t("attendance_question", barber.language, **_details(appointment, workspace, barber))
    buttons = _attendance_buttons(appointment, barber)
    for kind, send_after in (
        (NotificationKind.ATTENDANCE, appointment.end_at),
        (NotificationKind.ATTENDANCE_REPEAT, appointment.end_at + ATTENDANCE_REPEAT_AFTER),
    ):
        enqueue(
            barber,
            kind,
            question,
            buttons=buttons,
            send_after=send_after,
            dedupe_key=f"{kind}:{version}",
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )


def _attendance_buttons(appointment: Appointment, barber: TelegramUser) -> list[list[dict[str, str]]]:
    return [
        [
            callback_button(t("btn_yes", barber.language), callbacks.ATTENDED + str(appointment.id)),
            callback_button(t("btn_no", barber.language), callbacks.NO_SHOW + str(appointment.id)),
        ]
    ]


# --- Подстановки в тексты -------------------------------------------------------------


def format_when(start: datetime, end: datetime, tz: ZoneInfo, lang: str) -> str:
    """«Пн, 14 декабря · 11:00–12:00» по часам барбера."""
    lang = lang if lang in WEEKDAYS else "ru"
    local_start, local_end = start.astimezone(tz), end.astimezone(tz)
    day = f"{WEEKDAYS[lang][local_start.weekday()]}, {local_start.day} {MONTHS[lang][local_start.month - 1]}"
    return f"{day} · {local_start:%H:%M}–{local_end:%H:%M}"


def _details(appointment: Appointment, workspace: Workspace, recipient: TelegramUser) -> dict[str, str]:
    """Значения для текстов. Всё, что вводили люди, экранируется (раздел 6)."""
    tz = ZoneInfo(workspace.timezone)
    address = f"\n{html.escape(workspace.address)}" if workspace.address else ""
    return {
        "client": html.escape(appointment.client.name),
        "barber": html.escape(workspace.display_name),
        "service": html.escape(appointment.service_name),
        "when": format_when(appointment.start_at, appointment.end_at, tz, recipient.language),
        "time": f"{appointment.start_at.astimezone(tz):%H:%M}",
        "address": address,
    }
