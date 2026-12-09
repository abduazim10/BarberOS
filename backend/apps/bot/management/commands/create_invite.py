"""python manage.py create_invite — выдать одноразовую ссылку-приглашение барбера.

Пока нет админ-панели (этап 9), приглашения создаются этой командой.
"""

from __future__ import annotations

import asyncio
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.workspaces.invites import create_invite


async def _fetch_bot_username() -> str:
    from apps.bot.telegram_app import create_bot

    bot = create_bot()
    try:
        return (await bot.me()).username or ""
    finally:
        await bot.session.close()


class Command(BaseCommand):
    help = "Создать приглашение для барбера и показать ссылку"

    def handle(self, *args: Any, **options: Any) -> None:
        created = create_invite(created_by_telegram_id=None)
        username = settings.TELEGRAM_BOT_USERNAME
        if not username and settings.TELEGRAM_BOT_TOKEN:
            username = asyncio.run(_fetch_bot_username())
        expires = created.invite.expires_at.strftime("%Y-%m-%d %H:%M UTC")
        self.stdout.write(f"Приглашение действует до {expires}. Ссылка одноразовая:")
        if username:
            self.stdout.write(f"https://t.me/{username}?start={created.start_payload}")
        else:
            self.stdout.write(f"start-параметр: {created.start_payload} (задайте TELEGRAM_BOT_USERNAME)")
