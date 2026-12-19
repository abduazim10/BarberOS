"""Telegram-часть бота (aiogram 3): принять апдейт → вызвать сценарий из flows.py →
отправить ответы. Бизнес-логики здесь нет.

Сценарии синхронные (Django ORM), поэтому вызываются через sync_to_async.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonCommands,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    User,
    WebAppInfo,
)
from asgiref.sync import sync_to_async
from django.db import close_old_connections

from apps.booking.models import PaymentMethod
from apps.identity.services import BotUserProfile

from . import admin_actions, barber_actions, callbacks, client_actions, flows, payment_actions
from .replies import Button, ButtonKind, Reply
from .throttling import ThrottleMiddleware

logger = logging.getLogger(__name__)

router = Router(name="barberos")
# Бот работает только в личных чатах: в группах он молчит.
router.message.filter(F.chat.type == "private")
# Лимит частоты на сообщения и нажатия кнопок от одного человека (раздел 8, п. 8).
_throttle = ThrottleMiddleware()
router.message.outer_middleware(_throttle)
router.callback_query.outer_middleware(_throttle)


# --- Обработчики ---------------------------------------------------------------------


@router.message(CommandStart())
async def on_start(message: Message, command: CommandObject, bot: Bot) -> None:
    if message.from_user is None:
        return
    replies = await _run(flows.handle_start, _profile(message.from_user), command.args or "", await _context(bot))
    await _send(bot, message.from_user.id, replies)
    await _sync_menu_button(bot, message.from_user)


@router.message(Command("language"))
async def on_language_command(message: Message, bot: Bot) -> None:
    if message.from_user is None:
        return
    replies = await _run(flows.handle_language_command, _profile(message.from_user))
    await _send(bot, message.from_user.id, replies)


@router.message(F.contact)
async def on_contact(message: Message, bot: Bot) -> None:
    if message.from_user is None or message.contact is None:
        return
    contact = message.contact
    replies = await _run(
        flows.handle_contact, _profile(message.from_user), contact.user_id, contact.phone_number, await _context(bot)
    )
    await _send(bot, message.from_user.id, replies)
    await _sync_menu_button(bot, message.from_user)


@router.callback_query(F.data.startswith(flows.CALLBACK_LANGUAGE))
async def on_language_chosen(query: CallbackQuery, bot: Bot) -> None:
    language = (query.data or "").removeprefix(flows.CALLBACK_LANGUAGE)
    replies = await _run(flows.handle_language_choice, _profile(query.from_user), language, await _context(bot))
    await query.answer()
    await _send(bot, query.from_user.id, replies)
    await _sync_menu_button(bot, query.from_user)


@router.callback_query(F.data.startswith(flows.CALLBACK_BARBER))
async def on_barber_chosen(query: CallbackQuery, bot: Bot) -> None:
    # callback_data можно подделать, но сценарий заново проверяет барбера по slug,
    # как если бы клиент открыл его ссылку, — лишнего доступа это не даёт.
    slug = (query.data or "").removeprefix(flows.CALLBACK_BARBER)
    replies = await _run(flows.handle_pick_barber, _profile(query.from_user), slug, await _context(bot))
    await query.answer()
    await _send(bot, query.from_user.id, replies)


# --- Кнопки барбера: отмена с причиной, «Клиент пришёл?», оплата ----------------------


@router.callback_query(F.data.startswith(callbacks.CANCEL_APPOINTMENT))
async def on_cancel_request(query: CallbackQuery, bot: Bot) -> None:
    appointment_id = (query.data or "").removeprefix(callbacks.CANCEL_APPOINTMENT)
    replies = await _run(barber_actions.handle_cancel_request, _profile(query.from_user), appointment_id)
    await query.answer()
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data == callbacks.KEEP_APPOINTMENT)
async def on_keep(query: CallbackQuery, bot: Bot) -> None:
    replies = await _run(barber_actions.handle_keep, _profile(query.from_user))
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data.startswith(callbacks.ATTENDED) | F.data.startswith(callbacks.NO_SHOW))
async def on_attendance(query: CallbackQuery, bot: Bot) -> None:
    data = query.data or ""
    came = data.startswith(callbacks.ATTENDED)
    appointment_id = data.removeprefix(callbacks.ATTENDED if came else callbacks.NO_SHOW)
    replies = await _run(barber_actions.handle_attendance, _profile(query.from_user), appointment_id, came)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data.startswith(callbacks.PAID_CASH) | F.data.startswith(callbacks.PAID_CARD))
async def on_payment(query: CallbackQuery, bot: Bot) -> None:
    data = query.data or ""
    cash = data.startswith(callbacks.PAID_CASH)
    appointment_id = data.removeprefix(callbacks.PAID_CASH if cash else callbacks.PAID_CARD)
    method = PaymentMethod.CASH if cash else PaymentMethod.CARD
    replies = await _run(barber_actions.handle_payment, _profile(query.from_user), appointment_id, method)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


# --- Предоплата: [Я оплатил], чек, [Деньги пришли] / [Не пришли] -----------------------


@router.callback_query(F.data.startswith(callbacks.PAY_CLAIM))
async def on_pay_claim(query: CallbackQuery, bot: Bot) -> None:
    appointment_id = (query.data or "").removeprefix(callbacks.PAY_CLAIM)
    replies = await _run(payment_actions.handle_pay_claim, _profile(query.from_user), appointment_id)
    await query.answer()
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data.startswith(callbacks.PAY_OK) | F.data.startswith(callbacks.PAY_NO))
async def on_payment_decision(query: CallbackQuery, bot: Bot) -> None:
    data = query.data or ""
    arrived = data.startswith(callbacks.PAY_OK)
    appointment_id = data.removeprefix(callbacks.PAY_OK if arrived else callbacks.PAY_NO)
    replies = await _run(payment_actions.handle_payment_decision, _profile(query.from_user), appointment_id, arrived)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


@router.message(F.photo | F.document)
async def on_receipt(message: Message, bot: Bot) -> None:
    """Фото или файл: чек предоплаты. Сам файл не скачиваем — храним только ссылку Telegram."""
    if message.from_user is None:
        return
    if message.photo:
        receipt_ref = "photo:" + message.photo[-1].file_id  # самый крупный размер
    elif message.document:
        receipt_ref = "document:" + message.document.file_id
    else:
        return
    replies = await _run(payment_actions.handle_receipt, _profile(message.from_user), receipt_ref)
    await _send(bot, message.from_user.id, replies)


# --- Клиент: «Получится прийти?» и оценка визита (D37, D40) ----------------------------


@router.callback_query(F.data.startswith(callbacks.CLIENT_COMING) | F.data.startswith(callbacks.CLIENT_CANT_COME))
async def on_client_reply(query: CallbackQuery, bot: Bot) -> None:
    data = query.data or ""
    coming = data.startswith(callbacks.CLIENT_COMING)
    appointment_id = data.removeprefix(callbacks.CLIENT_COMING if coming else callbacks.CLIENT_CANT_COME)
    replies = await _run(client_actions.handle_client_reply, _profile(query.from_user), appointment_id, coming)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data.startswith(callbacks.RATE))
async def on_rating(query: CallbackQuery, bot: Bot) -> None:
    data = (query.data or "").removeprefix(callbacks.RATE)
    replies = await _run(client_actions.handle_rating, _profile(query.from_user), data)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


@router.callback_query(F.data == callbacks.REVIEW_SKIP)
async def on_review_skip(query: CallbackQuery, bot: Bot) -> None:
    replies = await _run(client_actions.handle_review_skip, _profile(query.from_user))
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


# --- Админ: подтверждение остановки и удаления барбера --------------------------------


@router.callback_query(F.data.startswith(callbacks.ADMIN_CONFIRM) | F.data.startswith(callbacks.ADMIN_CANCEL))
async def on_admin_confirmation(query: CallbackQuery, bot: Bot) -> None:
    data = query.data or ""
    confirmed = data.startswith(callbacks.ADMIN_CONFIRM)
    confirmation_id = data.removeprefix(callbacks.ADMIN_CONFIRM if confirmed else callbacks.ADMIN_CANCEL)
    handler = admin_actions.handle_admin_confirm if confirmed else admin_actions.handle_admin_cancel
    replies = await _run(handler, _profile(query.from_user), confirmation_id)
    await _answer_and_remove_buttons(query)
    await _send(bot, query.from_user.id, replies)


# Последним: любой другой текст. Клиент после оценки — текст отзыва;
# барбер, который отменяет запись, — причина отмены.
@router.message(F.text & ~F.text.startswith("/"))
async def on_text(message: Message, bot: Bot) -> None:
    if message.from_user is None or message.text is None:
        return
    replies = await _run(client_actions.handle_text, _profile(message.from_user), message.text)
    await _send(bot, message.from_user.id, replies)


# --- Вспомогательное -------------------------------------------------------------------


async def _sync_menu_button(bot: Bot, user: User) -> None:
    """Кнопка меню слева от поля ввода — по роли: «Админ-панель» или «Мой кабинет».

    Telegram хранит её для каждого чата отдельно. Ошибка здесь не должна мешать ответу бота.
    """
    button = await _run_one(flows.menu_button_for, _profile(user))
    menu: MenuButtonWebApp | MenuButtonCommands = (
        MenuButtonWebApp(text=button.text, web_app=WebAppInfo(url=button.url)) if button else MenuButtonCommands()
    )
    try:
        await bot.set_chat_menu_button(chat_id=user.id, menu_button=menu)
    except TelegramAPIError:
        logger.warning("Не удалось обновить кнопку меню", exc_info=True)


async def _answer_and_remove_buttons(query: CallbackQuery) -> None:
    """Убрать кнопки с нажатого сообщения, чтобы на них не нажимали повторно."""
    await query.answer()
    if isinstance(query.message, Message):
        try:
            await query.message.edit_reply_markup(reply_markup=None)
        except TelegramAPIError:
            pass  # сообщение слишком старое или кнопки уже убраны — не страшно


def _profile(user: User) -> BotUserProfile:
    return BotUserProfile(
        id=user.id,
        first_name=user.first_name or "",
        last_name=user.last_name or "",
        username=user.username or "",
        language_code=user.language_code or "",
    )


async def _context(bot: Bot) -> flows.BotContext:
    me = await bot.me()  # aiogram кэширует ответ getMe
    return flows.BotContext(bot_username=me.username or "")


async def _run_one(flow: Callable[..., Any], *args: Any) -> Any:
    """Выполнить синхронный сценарий (Django ORM) в отдельном потоке со свежим подключением к БД."""

    def call() -> Any:
        close_old_connections()
        try:
            return flow(*args)
        finally:
            close_old_connections()

    return await sync_to_async(call, thread_sensitive=True)()


async def _run(flow: Callable[..., list[Reply]], *args: Any) -> list[Reply]:
    """Выполнить синхронный сценарий, который возвращает ответы бота."""
    replies: list[Reply] = await _run_one(flow, *args)
    return replies


async def _send(bot: Bot, chat_id: int, replies: list[Reply]) -> None:
    for reply in replies:
        if reply.chat_id is None or reply.chat_id == chat_id:
            await bot.send_message(chat_id, reply.text, reply_markup=_markup(reply))
            continue
        # Сообщение другому человеку (например, барберу). Он мог заблокировать бота —
        # это не должно мешать ответить тому, кто написал.
        try:
            await bot.send_message(reply.chat_id, reply.text, reply_markup=_markup(reply))
        except TelegramAPIError:
            logger.warning("Не удалось отправить уведомление в чат %s", reply.chat_id, exc_info=True)


def _markup(reply: Reply) -> InlineKeyboardMarkup | ReplyKeyboardMarkup | ReplyKeyboardRemove | None:
    if reply.request_contact_button:
        button = KeyboardButton(text=reply.request_contact_button, request_contact=True)
        return ReplyKeyboardMarkup(keyboard=[[button]], resize_keyboard=True, one_time_keyboard=True)
    if reply.remove_keyboard:
        return ReplyKeyboardRemove()
    if reply.buttons:
        return InlineKeyboardMarkup(inline_keyboard=[[_inline_button(b) for b in row] for row in reply.buttons])
    return None


def _inline_button(button: Button) -> InlineKeyboardButton:
    if button.kind is ButtonKind.URL:
        return InlineKeyboardButton(text=button.text, url=button.value)
    if button.kind is ButtonKind.WEB_APP:
        return InlineKeyboardButton(text=button.text, web_app=WebAppInfo(url=button.value))
    return InlineKeyboardButton(text=button.text, callback_data=button.value)
