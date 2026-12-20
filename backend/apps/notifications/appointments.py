"""Какие сообщения отправить при изменении записи (раздел 6 спецификации).

Вызывается из booking/services.py внутри той же транзакции, что и изменение записи.

| Событие             | Кому                     | Когда                     |
|---------------------|--------------------------|---------------------------|
| Новая запись        | барберу (если записал клиент), с кнопкой [Отменить] | сразу |
| Карточка «Вы записаны» | клиенту, закрепляется (D39) | при подтверждении и после переноса |
| Перенос, отмена     | другой стороне           | сразу                     |
| «Получится прийти?» | клиенту, [Приду] [Не смогу] (D37) | за 24 ч            |
| «Скоро визит»       | клиенту, маршрут и такси (D38) | за 2 ч              |
| «Клиент пришёл?»    | барберу                  | в конце услуги и через 12 ч |
| Оценка визита       | клиенту, 1–5 ★ (D40)     | через 1 ч после отметки «пришёл» |

Клиенту без Telegram (заведён барбером вручную) ничего не отправляется — enqueue это проверяет.
"""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from apps.booking.models import Appointment, AppointmentStatus, Party
from apps.bot import callbacks
from apps.bot.texts import t
from apps.identity.models import TelegramUser
from apps.workspaces.links import has_location, route_url, taxi_url
from apps.workspaces.models import Workspace

from .models import NotificationAction, NotificationKind
from .queue import callback_button, cancel_pending, enqueue, url_button, web_app_button

REMINDER_24H = timedelta(hours=24)
REMINDER_2H = timedelta(hours=2)
ATTENDANCE_REPEAT_AFTER = timedelta(hours=12)
PAYMENT_REVIEW_REMINDER = timedelta(hours=1)
RATING_REQUEST_DELAY = timedelta(hours=1)  # просьба оценить визит — через час после отметки (D40)
RATING_STARS = range(1, 6)

# Отложенные сообщения, которые зависят от времени записи: при переносе их пересоздаём,
# при отмене — снимаем.
SCHEDULED_KINDS = [
    NotificationKind.REMINDER_24H,
    NotificationKind.REMINDER_2H,
    NotificationKind.ATTENDANCE,
    NotificationKind.ATTENDANCE_REPEAT,
]

WEEKDAYS_FULL = {
    "ru": ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"],
    "uz": ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"],
}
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
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    if appointment.status == AppointmentStatus.AWAITING_PAYMENT:
        # Предоплата (3.5): клиенту — реквизиты и кнопка «Я оплатил». Барбер узнает о записи,
        # когда придёт чек; напоминания и «Клиент пришёл?» — после подтверждения оплаты.
        payment_details(appointment, workspace)
        return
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
        _notify_shop_owner(appointment, workspace)
    booking_card(appointment, workspace, title_key="card_title")
    _schedule(appointment, workspace)


def _notify_shop_owner(appointment: Appointment, workspace: Workspace) -> None:
    """Владельцу шопа — о записи к другому мастеру, если он это включил (3.16, п. 8; по умолчанию выключено).

    shortcut: записи с предоплатой владелец так не узнаёт; добавить в подтверждение оплаты, если попросят.
    """
    shop = workspace.shop
    if shop is None or not shop.notify_other_bookings or shop.owner_id == workspace.owner_id:
        return
    owner = shop.owner
    enqueue(
        owner,
        NotificationKind.SHOP_NEW_APPOINTMENT,
        t("notify_shop_appointment", owner.language, **_details(appointment, workspace, owner)),
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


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
    # Клиенту — новая карточка с новым временем; старую воркер открепит сам.
    booking_card(appointment, workspace, title_key="card_title_moved")
    _schedule(appointment, workspace)


def appointment_cancelled(appointment: Appointment, workspace: Workspace, by: Party) -> None:
    cancel_pending(appointment.id)
    unpin_booking_card(appointment)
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


def attendance_marked(appointment: Appointment, workspace: Workspace) -> None:
    """Барбер ответил на «Клиент пришёл?»: повторный вопрос не нужен, карточка записи больше
    не нужна в закрепе, а если клиент пришёл — через час просим оценить визит (D40)."""
    cancel_pending(appointment.id, [NotificationKind.ATTENDANCE, NotificationKind.ATTENDANCE_REPEAT])
    unpin_booking_card(appointment)
    if appointment.status == AppointmentStatus.COMPLETED:
        rating_request(appointment, workspace)


def client_cant_come(appointment: Appointment, workspace: Workspace) -> None:
    """Клиент ответил «Не смогу» (D37): барберу — сообщение с кнопкой [Отменить]. Запись не меняется."""
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    enqueue(
        barber,
        NotificationKind.CLIENT_CANT_COME,
        t("notify_client_cant_come", barber.language, **_details(appointment, workspace, barber)),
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


# --- Карточка «Вы записаны» и оценка (D39, D40) -----------------------------------------


def booking_card(appointment: Appointment, workspace: Workspace, *, title_key: str) -> None:
    """Клиенту — картинка «Вы записаны» с подписью и кнопками. Картинку рисует воркер в момент
    отправки (cards.py), он же закрепляет сообщение и открепляет прежнюю карточку."""
    client_user = appointment.client.telegram_user
    if client_user is None:
        return
    lang = client_user.language
    buttons: list[list[dict[str, Any]]] = []
    row: list[dict[str, Any]] = []
    if has_location(workspace):
        row.append(url_button(t("btn_route", lang), route_url(workspace)))
    if settings.MINI_APP_URL:
        row.append(web_app_button(t("btn_my_appointments", lang), f"{settings.MINI_APP_URL}?mode=client"))
    if row:
        buttons.append(row)
    enqueue(
        client_user,
        NotificationKind.CONFIRMED,
        t(
            "card_caption",
            lang,
            **_details(appointment, workspace, client_user),
            title=t(title_key, lang),
            payment=_payment_line(appointment, lang),
        ),
        buttons=buttons,
        action=NotificationAction.BOOKING_CARD,
        dedupe_key=f"card:{appointment.id}:{appointment.version}",
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def unpin_booking_card(appointment: Appointment) -> None:
    """Открепить карточку записи в чате клиента (после отмены или визита)."""
    client_user = appointment.client.telegram_user
    if client_user is None:
        return
    enqueue(
        client_user,
        NotificationKind.CARD_UNPIN,
        "",
        action=NotificationAction.UNPIN_CARD,
        dedupe_key=f"unpin:{appointment.id}:{appointment.version}",
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def rating_request(appointment: Appointment, workspace: Workspace) -> None:
    """Через час после визита клиенту — «Как прошёл визит?» и кнопки 1–5 ★ (D40)."""
    client_user = appointment.client.telegram_user
    if client_user is None:
        return
    lang = client_user.language
    marked_at = appointment.attendance_marked_at or timezone.now()
    stars = [callback_button(f"{rating} ★", f"{callbacks.RATE}{rating}:{appointment.id}") for rating in RATING_STARS]
    enqueue(
        client_user,
        NotificationKind.RATING_REQUEST,
        t("rating_request", lang, **_details(appointment, workspace, client_user)),
        buttons=[stars],
        send_after=marked_at + RATING_REQUEST_DELAY,
        dedupe_key=f"rating:{appointment.id}",
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def _payment_line(appointment: Appointment, lang: str) -> str:
    """«300 000 сум, на месте» или «предоплата 100 000 сум внесена, на месте 200 000 сум»."""
    prepaid = appointment.prepayment_amount
    if prepaid and appointment.status == AppointmentStatus.CONFIRMED:
        return t(
            "card_payment_prepaid",
            lang,
            prepaid=format_money(prepaid, lang),
            rest=format_money(appointment.price - prepaid, lang),
        )
    return t("card_payment_on_site", lang, price=format_money(appointment.price, lang))


# --- Предоплата (раздел 3.5) ------------------------------------------------------------


def payment_details(appointment: Appointment, workspace: Workspace) -> None:
    """Клиенту: сумма, карта, срок и кнопка «Я оплатил»."""
    client_user = appointment.client.telegram_user
    if client_user is None or appointment.prepayment_amount is None or appointment.hold_expires_at is None:
        return
    lang = client_user.language
    tz = ZoneInfo(workspace.timezone)
    enqueue(
        client_user,
        NotificationKind.PAYMENT_DETAILS,
        t(
            "payment_details",
            lang,
            **_details(appointment, workspace, client_user),
            amount=format_money(appointment.prepayment_amount, lang),
            card=format_card(workspace.card_number),
            holder=html.escape(workspace.card_holder),
            deadline=f"{appointment.hold_expires_at.astimezone(tz):%H:%M}",
        ),
        buttons=[[callback_button(t("btn_i_paid", lang), callbacks.PAY_CLAIM + str(appointment.id))]],
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def receipt_requested(appointment: Appointment) -> None:
    """Клиент нажал «Я оплатил» в Mini App — бот просит прислать чек в чат."""
    client_user = appointment.client.telegram_user
    if client_user is not None:
        enqueue(
            client_user,
            NotificationKind.RECEIPT_REQUEST,
            t("send_receipt", client_user.language),
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )


def receipt_received(appointment: Appointment, workspace: Workspace) -> None:
    """Барберу: чек клиента с кнопками [Деньги пришли] [Не пришли]; через час — напоминание (3.5, п. 6)."""
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    lang = barber.language
    text = t(
        "receipt_for_barber",
        lang,
        **_details(appointment, workspace, barber),
        amount=format_money(appointment.prepayment_amount or 0, lang),
    )
    buttons = [
        [
            callback_button(t("btn_money_arrived", lang), callbacks.PAY_OK + str(appointment.id)),
            callback_button(t("btn_money_missing", lang), callbacks.PAY_NO + str(appointment.id)),
        ]
    ]
    enqueue(
        barber,
        NotificationKind.RECEIPT,
        text,
        buttons=buttons,
        media=appointment.receipt_file_ref,
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )
    claimed_at = appointment.payment_claimed_at or appointment.updated_at
    enqueue(
        barber,
        NotificationKind.PAYMENT_REVIEW_REMINDER,
        f"{t('payment_review_reminder', lang)}\n\n{text}",
        buttons=buttons,
        send_after=claimed_at + PAYMENT_REVIEW_REMINDER,
        dedupe_key=f"payment_reminder:{appointment.id}:{appointment.version}",
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def prepayment_confirmed(appointment: Appointment, workspace: Workspace) -> None:
    """«Деньги пришли»: клиенту — карточка записи, дальше обычные напоминания и вопрос о приходе."""
    cancel_pending(appointment.id, [NotificationKind.PAYMENT_REVIEW_REMINDER])
    booking_card(appointment, workspace, title_key="card_title_paid")
    _schedule(appointment, workspace)


def hold_expired(appointment: Appointment, workspace: Workspace) -> None:
    """Клиент не прислал чек вовремя — бронь сгорела, время свободно."""
    cancel_pending(appointment.id)
    client_user = appointment.client.telegram_user
    if client_user is not None:
        enqueue(
            client_user,
            NotificationKind.HOLD_EXPIRED,
            t("notify_hold_expired", client_user.language, **_details(appointment, workspace, client_user)),
            workspace_id=appointment.workspace_id,
            appointment_id=appointment.id,
        )


def payment_not_received_reason(lang: str) -> str:
    """Причина отмены по кнопке «Не пришли» — на языке клиента (3.5, п. 5)."""
    return t("reason_payment_not_received", lang)


def card_changed(workspace: Workspace) -> None:
    """Барберу: карта для предоплаты изменена (раздел 8, п. 7)."""
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    enqueue(
        barber,
        NotificationKind.CARD_CHANGED,
        t("notify_card_changed", barber.language, card=mask_card(workspace.card_number)),
        workspace_id=workspace.id,
    )


def shop_owner_changed(workspace: Workspace, owner: TelegramUser, area: str) -> None:
    """Мастеру: владелец шопа изменил его услуги, график, выходные или записи (D56).

    Правки одного раздела за 10 минут сливаются в одно сообщение (оно уходит через 2 минуты)."""
    barber = workspace.owner
    if barber is None:
        return
    now = timezone.now()
    enqueue(
        barber,
        NotificationKind.SHOP_OWNER_CHANGED,
        t(
            "notify_shop_owner_changed",
            barber.language,
            owner=html.escape(owner.first_name or ""),
            area=t(f"owner_area_{area}", barber.language),
        ),
        send_after=now + timedelta(minutes=2),
        workspace_id=workspace.id,
        dedupe_key=f"owner_change:{workspace.id}:{area}:{int(now.timestamp() // 600)}",
    )


# --- Отложенные сообщения -----------------------------------------------------------


def _schedule(appointment: Appointment, workspace: Workspace) -> None:
    """Напоминания клиенту и вопрос барберу «Клиент пришёл?» к текущему времени записи.

    В dedupe_key входит версия записи: после переноса появляются новые сообщения,
    а повторный вызов для той же версии дублей не создаёт.
    """
    client_user, barber = appointment.client.telegram_user, workspace.owner
    version = f"{appointment.id}:{appointment.version}"
    if client_user is not None:
        _reminder_24h(appointment, workspace, client_user, version)
        _reminder_2h(appointment, workspace, client_user, version)
    if barber is None:
        return  # барбер ушёл из шопа (D49)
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


def _reminder_24h(appointment: Appointment, workspace: Workspace, client_user: TelegramUser, version: str) -> None:
    """«Завтра ждём вас. Получится прийти?» [Приду] [Не смогу] (D37)."""
    lang = client_user.language
    buttons = [
        [
            callback_button(t("btn_coming", lang), callbacks.CLIENT_COMING + str(appointment.id)),
            callback_button(t("btn_cant_come", lang), callbacks.CLIENT_CANT_COME + str(appointment.id)),
        ]
    ]
    enqueue(
        client_user,
        NotificationKind.REMINDER_24H,
        t("reminder_24h", lang, **_details(appointment, workspace, client_user)),
        buttons=buttons,
        send_after=appointment.start_at - REMINDER_24H,
        dedupe_key=f"{NotificationKind.REMINDER_24H}:{version}",
        workspace_id=appointment.workspace_id,
        appointment_id=appointment.id,
    )


def _reminder_2h(appointment: Appointment, workspace: Workspace, client_user: TelegramUser, version: str) -> None:
    """«Скоро визит»: адрес, описание места, «что ждёт на месте», маршрут и такси (D38)."""
    lang = client_user.language
    place = f"\n{html.escape(workspace.place_description)}" if workspace.place_description else ""
    arrival = t("reminder_arrival", lang, note=html.escape(workspace.arrival_note)) if workspace.arrival_note else ""
    buttons: list[list[dict[str, str]]] = []
    if has_location(workspace):
        buttons.append(
            [
                url_button(t("btn_route", lang), route_url(workspace)),
                url_button(t("btn_taxi", lang), taxi_url(workspace)),
            ]
        )
    enqueue(
        client_user,
        NotificationKind.REMINDER_2H,
        t("reminder_2h", lang, **_details(appointment, workspace, client_user), place=place, arrival=arrival),
        buttons=buttons,
        send_after=appointment.start_at - REMINDER_2H,
        dedupe_key=f"{NotificationKind.REMINDER_2H}:{version}",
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


def format_money(amount: object, lang: str) -> str:
    """«37 500 сум» — пробелы между тысячами, без тийинов."""
    whole = int(Decimal(str(amount)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    currency = "so‘m" if lang == "uz" else "сум"
    return f"{whole:,}".replace(",", "\u00a0") + f"\u00a0{currency}"


def format_card(number: str) -> str:
    """«8600 1234 5678 9012» — по четыре цифры, моноширинно, чтобы удобно скопировать."""
    groups = " ".join(number[index : index + 4] for index in range(0, len(number), 4))
    return f"<code>{groups}</code>"


def mask_card(number: str) -> str:
    """«8600 •••• •••• 9012» — для журнала и уведомлений (D23)."""
    return f"{number[:4]} •••• •••• {number[-4:]}" if len(number) >= 8 else "••••"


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
