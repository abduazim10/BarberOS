"""Сценарии бота: что ответить на /start, контакт, выбор языка и т. д.

Это обычный синхронный Django-код без aiogram: на вход — кто написал и что прислал,
на выход — список ответов Reply. Telegram-часть (handlers.py) только доставляет ответы.

Маршрутизация /start (раздел 3.1 спецификации):
    /start inv_<токен>  → регистрация барбера по приглашению
    /start b_<slug>     → клиент пришёл по ссылке барбера
    /start c_<...>      → клиент, заведённый барбером вручную, подключается к боту (раздел 3.13)
    /start s_<slug>     → клиент пришёл по ссылке барбершопа: выбор барбера (раздел 3.16)
    /start              → домашний экран: админ / барбер / выбор барбера / инфоблок
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.clients.linking import LinkOutcome, redeem_client_link
from apps.clients.manual import CLIENT_LINK_PREFIX
from apps.clients.services import bookable_barbers_of, get_or_create_client_card, is_blocked_by
from apps.identity.models import TelegramUser
from apps.identity.roles import is_admin
from apps.identity.services import BotUserProfile, ContactRejected, save_own_contact, upsert_telegram_user
from apps.workspaces import link_stats, shops
from apps.workspaces.invites import INVITE_PAYLOAD_PREFIX, InviteError, ensure_invite_usable, redeem_invite
from apps.workspaces.models import LinkEventKind, Workspace, WorkspaceStatus, shop_by_slug, workspace_by_slug

from . import callbacks
from .replies import Button, Reply, callback, link, web_app
from .texts import SUPPORTED_LANGUAGES, t

BARBER_PAYLOAD_PREFIX = "b_"
CALLBACK_LANGUAGE = callbacks.LANGUAGE
CALLBACK_BARBER = callbacks.PICK_BARBER

# Telegram пропускает в start-параметре только такие символы, длина до 64.
_VALID_PAYLOAD = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


@dataclass(frozen=True)
class BotContext:
    """Сведения о самом боте, нужные для ссылок вида t.me/<бот>?start=..."""

    bot_username: str


def bot_user(profile: BotUserProfile) -> TelegramUser:
    """Пользователь, который сейчас пишет боту. Раз он пишет — значит, бот не заблокирован:
    снимаем отметку, и уведомления ему снова будут отправляться."""
    user = upsert_telegram_user(profile)
    if user.bot_blocked_at is not None:
        user.bot_blocked_at = None
        user.save(update_fields=["bot_blocked_at", "updated_at"])
    return user


# --- Точки входа (их вызывает handlers.py) ----------------------------------------


@transaction.atomic
def handle_start(profile: BotUserProfile, payload: str, ctx: BotContext) -> list[Reply]:
    user = bot_user(profile)
    payload = payload if _VALID_PAYLOAD.match(payload or "") else ""
    _remember_pending(user, payload)
    if user.language_chosen_at is None:
        return [_language_prompt(user.language)]
    return _continue(user, payload, ctx)


@transaction.atomic
def handle_language_choice(profile: BotUserProfile, language: str, ctx: BotContext) -> list[Reply]:
    if language not in SUPPORTED_LANGUAGES:
        return []
    user = bot_user(profile)
    user.language = language
    user.language_chosen_at = timezone.now()
    user.save(update_fields=["language", "language_chosen_at", "updated_at"])
    return [Reply(t("language_saved", language)), *_continue(user, user.pending_start_payload, ctx)]


@transaction.atomic
def handle_language_command(profile: BotUserProfile) -> list[Reply]:
    user = bot_user(profile)
    return [_language_prompt(user.language)]


@transaction.atomic
def handle_contact(
    profile: BotUserProfile, contact_owner_telegram_id: int | None, phone: str, ctx: BotContext
) -> list[Reply]:
    user = bot_user(profile)
    try:
        save_own_contact(user, contact_owner_telegram_id, phone)
    except ContactRejected as rejected:
        text_key = "contact_not_own" if rejected.reason == "not_own_contact" else "contact_bad_phone"
        return [Reply(t(text_key, user.language), request_contact_button=t("btn_send_contact", user.language))]
    confirmation = Reply(t("contact_saved", user.language), remove_keyboard=True)
    _count_registration(user, user.pending_start_payload)
    return [confirmation, *_continue(user, user.pending_start_payload, ctx)]


def _count_registration(user: TelegramUser, payload: str) -> None:
    """Поделился номером, придя по ссылке барбера или шопа — «зарегистрировался» в статистике (D55)."""
    visitor = link_stats.visitor_key("tg", user.telegram_id)
    if payload.startswith(BARBER_PAYLOAD_PREFIX):
        workspace = workspace_by_slug(payload.removeprefix(BARBER_PAYLOAD_PREFIX))
        link_stats.record(LinkEventKind.REGISTERED, visitor, workspace=workspace)
    elif payload.startswith(shops.SHOP_PAYLOAD_PREFIX):
        shop = shop_by_slug(payload.removeprefix(shops.SHOP_PAYLOAD_PREFIX))
        link_stats.record(LinkEventKind.REGISTERED, visitor, shop=shop)


@transaction.atomic
def handle_pick_barber(profile: BotUserProfile, slug: str, ctx: BotContext) -> list[Reply]:
    """Клиент выбрал барбера из списка «К кому записаться в этот раз?»."""
    user = bot_user(profile)
    return _barber_link_flow(user, slug, ctx)


# --- Маршрутизация -------------------------------------------------------------------


def _continue(user: TelegramUser, payload: str, ctx: BotContext) -> list[Reply]:
    if payload.startswith(INVITE_PAYLOAD_PREFIX):
        return _invite_flow(user, payload.removeprefix(INVITE_PAYLOAD_PREFIX))
    if payload.startswith(BARBER_PAYLOAD_PREFIX):
        return _barber_link_flow(user, payload.removeprefix(BARBER_PAYLOAD_PREFIX), ctx)
    if payload.startswith(CLIENT_LINK_PREFIX):
        return _client_link_flow(user, payload)
    if payload.startswith(shops.SHOP_PAYLOAD_PREFIX):
        return _shop_link_flow(user, payload.removeprefix(shops.SHOP_PAYLOAD_PREFIX))
    _forget_pending(user)
    return _home(user, ctx)


def _client_link_flow(user: TelegramUser, payload: str) -> list[Reply]:
    """Клиент, которого барбер завёл вручную, подключается к боту по ссылке (раздел 3.13)."""
    lang = user.language
    if not user.has_verified_phone:
        _remember_pending(user, payload)
        return [Reply(t("ask_contact_client_link", lang), request_contact_button=t("btn_send_contact", lang))]

    result = redeem_client_link(payload, user)
    _forget_pending(user)
    workspace = result.workspace
    if result.outcome is LinkOutcome.INVALID or workspace is None:
        return [Reply(t("client_link_invalid", lang))]
    if result.outcome is LinkOutcome.OWN_LINK:
        return [Reply(t("client_link_own", lang))]

    barber = workspace.owner
    if barber is None:
        return [Reply(t("client_link_invalid", lang))]
    client_name = html.escape(result.client_name)
    if result.outcome in (LinkOutcome.LINKED, LinkOutcome.MERGED):
        return [
            Reply(t("client_linked", lang, name=html.escape(workspace.display_name))),
            _barber_card(workspace, lang),
            Reply(t("barber_client_linked", barber.language, name=client_name), chat_id=barber.telegram_id),
        ]
    barber_text_key = (
        "barber_client_link_blocked" if result.outcome is LinkOutcome.LINK_BLOCKED else "barber_client_link_mismatch"
    )
    return [
        Reply(t("client_link_mismatch", lang)),
        Reply(t(barber_text_key, barber.language, name=client_name), chat_id=barber.telegram_id),
    ]


def _invite_flow(user: TelegramUser, token: str) -> list[Reply]:
    lang = user.language
    try:
        ensure_invite_usable(token, user)
        if not user.has_verified_phone:
            # Сначала телефон; после контакта сценарий продолжится с этой же ссылки.
            _remember_pending(user, INVITE_PAYLOAD_PREFIX + token)
            return [Reply(t("ask_contact_barber", lang), request_contact_button=t("btn_send_contact", lang))]
        workspace = redeem_invite(token, user)
    except InviteError as error:
        _forget_pending(user)
        return [Reply(t(f"invite_{error.reason}", lang))]
    _forget_pending(user)
    if workspace.status == WorkspaceStatus.ACTIVE and workspace.active_until:
        until = workspace.active_until.astimezone(ZoneInfo(workspace.timezone)).strftime("%d.%m.%Y")
        text = t("invite_ok_trial", lang, until=until)
    else:
        text = t("invite_ok", lang)
    return [Reply(_with_note(text, _cabinet_note(lang)), buttons=_cabinet_buttons(lang))]


def _barber_link_flow(user: TelegramUser, slug: str, ctx: BotContext) -> list[Reply]:
    lang = user.language
    workspace = workspace_by_slug(slug)
    if workspace is None:
        return _finish(user, Reply(t("link_not_found", lang)))
    if workspace.owner_id == user.id:
        return _finish(user, Reply(t("own_link", lang)))
    link_stats.record(LinkEventKind.OPENED, link_stats.visitor_key("tg", user.telegram_id), workspace=workspace)
    if workspace.status == WorkspaceStatus.PENDING_ACTIVATION:
        return _finish(user, Reply(t("barber_not_open", lang)))
    if workspace.status != WorkspaceStatus.ACTIVE:
        return _finish(user, Reply(t("barber_unavailable", lang)))
    if not user.has_verified_phone:
        _remember_pending(user, BARBER_PAYLOAD_PREFIX + workspace.slug)
        text = t("ask_contact_client", lang, name=html.escape(workspace.display_name))
        return [Reply(text, request_contact_button=t("btn_send_contact", lang))]
    if is_blocked_by(workspace, user):
        return _finish(user, Reply(t("client_blocked", lang)))
    get_or_create_client_card(workspace, user)
    return _finish(user, _barber_card(workspace, lang))


def _shop_link_flow(user: TelegramUser, slug: str) -> list[Reply]:
    """Ссылка барбершопа (3.16): после телефона — кнопка списка барберов шопа в Mini App."""
    lang = user.language
    shop = shop_by_slug(slug)
    if shop is None:
        return _finish(user, Reply(t("link_not_found", lang)))
    link_stats.record(LinkEventKind.OPENED, link_stats.visitor_key("tg", user.telegram_id), shop=shop)
    status = shops.shop_status(shop)
    if status == WorkspaceStatus.PENDING_ACTIVATION:
        return _finish(user, Reply(t("barber_not_open", lang)))
    if status != WorkspaceStatus.ACTIVE:
        return _finish(user, Reply(t("barber_unavailable", lang)))
    name = html.escape(shop.display_name)
    if not user.has_verified_phone:
        _remember_pending(user, shops.SHOP_PAYLOAD_PREFIX + shop.slug)
        return [Reply(t("ask_contact_shop", lang, name=name), request_contact_button=t("btn_send_contact", lang))]
    text = t("shop_card", lang, name=name)
    if not settings.MINI_APP_URL:
        return _finish(user, Reply(_with_note(text, t("booking_soon", lang))))
    owner = shops.owner_workspace(shop)
    button = web_app(
        t("btn_choose_barber", lang),
        mini_app_url(mode="client", shop=shop.slug, theme=owner.chosen_theme if owner else ""),
    )
    return _finish(user, Reply(text, buttons=[[button]]))


def _home(user: TelegramUser, ctx: BotContext) -> list[Reply]:
    """Домашний экран для /start без ссылки. Человек может быть сразу и админом,
    и барбером, и клиентом — показываем всё, что к нему относится."""
    lang = user.language
    replies: list[Reply] = []
    if is_admin(user):
        replies.append(Reply(t("admin_home", lang), buttons=_mini_app_buttons("btn_admin", lang, mode="admin")))
    own_workspace = Workspace.objects.filter(owner=user).select_related("shop").first()
    if own_workspace is not None:
        replies.append(_barber_home(own_workspace, lang, ctx))
    barbers = bookable_barbers_of(user)
    if len(barbers) == 1:
        replies.append(_barber_card(barbers[0], lang))
    elif len(barbers) > 1:
        replies.append(Reply(t("choose_barber", lang), buttons=[[_pick_barber_button(barber)] for barber in barbers]))
    if not replies:
        replies.append(_info_block(lang))
    return replies


# --- Готовые ответы ---------------------------------------------------------------


def _language_prompt(lang: str) -> Reply:
    buttons = [[callback("Русский", CALLBACK_LANGUAGE + "ru"), callback("O‘zbekcha", CALLBACK_LANGUAGE + "uz")]]
    return Reply(t("choose_language", lang), buttons=buttons)


def _info_block(lang: str) -> Reply:
    rows: list[list[Button]] = []
    if settings.ADMIN_CONTACT_USERNAME:
        rows.append([link(t("btn_i_am_master", lang), f"https://t.me/{settings.ADMIN_CONTACT_USERNAME}")])
    rows.append([callback("Русский", CALLBACK_LANGUAGE + "ru"), callback("O‘zbekcha", CALLBACK_LANGUAGE + "uz")])
    return Reply(t("info_block", lang), buttons=rows)


@dataclass(frozen=True)
class MenuButton:
    """Кнопка меню Telegram слева от поля ввода: открывает Mini App в нужном режиме."""

    text: str
    url: str


@transaction.atomic
def menu_button_for(profile: BotUserProfile) -> MenuButton | None:
    """Какую кнопку меню показать этому человеку. Роль определяет сервер:
    админ → «Админ-панель», барбер → «Мой кабинет», клиент → «Мой кабинет» (его записи).
    None — оставить обычное меню команд (незнакомец или Mini App не настроен)."""
    if not settings.MINI_APP_URL:
        return None
    user = bot_user(profile)
    lang = user.language
    if is_admin(user):
        return MenuButton(t("btn_admin", lang), mini_app_url(mode="admin"))
    if Workspace.objects.filter(owner=user).exists():
        return MenuButton(t("btn_cabinet", lang), mini_app_url(mode="barber"))
    if user.has_verified_phone:
        return MenuButton(t("btn_cabinet", lang), mini_app_url(mode="client"))
    return None


def _pick_barber_button(workspace: Workspace) -> Button:
    """Кнопка в списке «К кому записаться?»: сразу открывает запись в Mini App.

    Без Mini App (адрес не задан) — запасной вариант: бот присылает карточку барбера.
    """
    if settings.MINI_APP_URL:
        return web_app(
            workspace.display_name, mini_app_url(mode="client", barber=workspace.slug, theme=workspace.chosen_theme)
        )
    return callback(workspace.display_name, CALLBACK_BARBER + workspace.slug)


def _barber_card(workspace: Workspace, lang: str) -> Reply:
    text = t("barber_card", lang, name=html.escape(workspace.display_name))
    if not settings.MINI_APP_URL:
        return Reply(_with_note(text, t("booking_soon", lang)))
    button = web_app(
        t("btn_book", lang), mini_app_url(mode="client", barber=workspace.slug, theme=workspace.chosen_theme)
    )
    return Reply(text, buttons=[[button]])


def _barber_home(workspace: Workspace, lang: str, ctx: BotContext) -> Reply:
    if workspace.status == WorkspaceStatus.ACTIVE:
        text = t("barber_home_active", lang, link=html.escape(client_link(workspace, ctx)))
        if workspace.is_shop_owner and workspace.shop is not None:
            shop_url = f"https://t.me/{ctx.bot_username}?start={shops.SHOP_PAYLOAD_PREFIX}{workspace.shop.slug}"
            text += "\n\n" + t("shop_home_link", lang, link=html.escape(shop_url))
    elif workspace.status == WorkspaceStatus.PENDING_ACTIVATION:
        text = t("barber_home_pending", lang)
    else:
        return Reply(t("barber_home_stopped", lang))
    return Reply(_with_note(text, _cabinet_note(lang)), buttons=_cabinet_buttons(lang))


def client_link(workspace: Workspace, ctx: BotContext) -> str:
    """Ссылка, которую барбер отправляет клиентам."""
    return f"https://t.me/{ctx.bot_username}?start={BARBER_PAYLOAD_PREFIX}{workspace.slug}"


def _cabinet_buttons(lang: str) -> list[list[Button]]:
    return _mini_app_buttons("btn_cabinet", lang, mode="barber")


def _cabinet_note(lang: str) -> str:
    # Пока Mini App нет (этап 5), честно пишем, что кабинет скоро откроется.
    return "" if settings.MINI_APP_URL else t("cabinet_soon", lang)


def _mini_app_buttons(text_key: str, lang: str, mode: str) -> list[list[Button]]:
    if not settings.MINI_APP_URL:
        return []
    return [[web_app(t(text_key, lang), mini_app_url(mode=mode))]]


def mini_app_url(**params: str) -> str:
    """theme — чтобы приложение сразу открылось в цветах мастера, до ответа сервера (D62)."""
    return f"{settings.MINI_APP_URL}?{urlencode({key: value for key, value in params.items() if value})}"


def _with_note(text: str, note: str) -> str:
    return f"{text}\n\n{note}" if note else text


# --- Отложенная ссылка /start ---------------------------------------------------------


def _remember_pending(user: TelegramUser, payload: str) -> None:
    if user.pending_start_payload != payload:
        user.pending_start_payload = payload
        user.save(update_fields=["pending_start_payload", "updated_at"])


def _forget_pending(user: TelegramUser) -> None:
    _remember_pending(user, "")


def _finish(user: TelegramUser, reply: Reply) -> list[Reply]:
    """Сценарий ссылки завершён (успешно или нет) — больше её не продолжаем."""
    _forget_pending(user)
    return [reply]
