"""Запуск бота: polling для локальной разработки, webhook для production."""

from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web
from django.conf import settings

from .handlers import router

logger = logging.getLogger(__name__)

WEBHOOK_PATH = "/telegram/webhook"
MIN_WEBHOOK_SECRET_LENGTH = 32

BOT_COMMANDS = [
    BotCommand(command="start", description="Начать / Boshlash"),
    BotCommand(command="language", description="Язык / Til"),
]


def create_bot() -> Bot:
    return Bot(token=settings.TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def create_dispatcher() -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


async def run_polling() -> None:
    """Локальная разработка: бот сам забирает апдейты, публичный HTTPS не нужен."""
    bot, dispatcher = create_bot(), create_dispatcher()
    me = await bot.me()
    logger.info("Бот @%s запущен (polling)", me.username)
    # Если раньше был выставлен webhook, polling не получит апдейты — снимаем его.
    await bot.delete_webhook(drop_pending_updates=False)
    await bot.set_my_commands(BOT_COMMANDS)
    await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())


def run_webhook(host: str, port: int) -> None:
    """Production: Telegram присылает апдейты на HTTPS-адрес за Nginx.

    Каждый запрос должен нести секрет в заголовке X-Telegram-Bot-Api-Secret-Token,
    иначе aiogram отвечает 401 — чужие POST-запросы на webhook не обрабатываются.
    """
    secret = settings.TELEGRAM_WEBHOOK_SECRET
    if len(secret) < MIN_WEBHOOK_SECRET_LENGTH:
        raise RuntimeError(f"TELEGRAM_WEBHOOK_SECRET должен быть не короче {MIN_WEBHOOK_SECRET_LENGTH} символов")
    if not settings.TELEGRAM_WEBHOOK_URL.startswith("https://"):
        raise RuntimeError("TELEGRAM_WEBHOOK_URL должен начинаться с https://")

    bot, dispatcher = create_bot(), create_dispatcher()

    async def on_startup(bot: Bot) -> None:
        await bot.set_webhook(
            url=settings.TELEGRAM_WEBHOOK_URL,
            secret_token=secret,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )
        await bot.set_my_commands(BOT_COMMANDS)

    dispatcher.startup.register(on_startup)
    app = web.Application()
    SimpleRequestHandler(dispatcher=dispatcher, bot=bot, secret_token=secret).register(app, path=WEBHOOK_PATH)
    setup_application(app, dispatcher, bot=bot)
    web.run_app(app, host=host, port=port)
