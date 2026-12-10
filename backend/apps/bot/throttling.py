"""Лимит частоты для бота (раздел 8, п. 8): нажатия кнопок и сообщения от одного человека.

Скрипт или залипшая кнопка не должны заваливать сервер запросами. Окно скользящее:
не больше LIMIT событий за WINDOW_SECONDS от одного Telegram-пользователя. Лишние события
отбрасываются; на нажатие кнопки Telegram получает короткий ответ «Слишком часто».

Счётчики живут в памяти процесса бота — бот работает одним процессом, этого достаточно.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

LIMIT = 20
WINDOW_SECONDS = 10.0
TOO_OFTEN = "Слишком часто. Подождите несколько секунд. / Juda tez. Bir necha soniya kuting."


class RateLimiter:
    """Скользящее окно: помнит моменты последних событий каждого пользователя."""

    def __init__(
        self, limit: int = LIMIT, window_seconds: float = WINDOW_SECONDS, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self._events: dict[int, deque[float]] = defaultdict(deque)

    def allow(self, user_id: int) -> bool:
        now = self.clock()
        events = self._events[user_id]
        while events and now - events[0] > self.window:
            events.popleft()
        if len(events) >= self.limit:
            return False
        events.append(now)
        return True


class ThrottleMiddleware(BaseMiddleware):
    """Пропускает событие в обработчик, только если пользователь не превысил лимит."""

    def __init__(self, limiter: RateLimiter | None = None) -> None:
        self.limiter = limiter or RateLimiter()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or self.limiter.allow(user.id):
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await event.answer(TOO_OFTEN, show_alert=False)
        elif isinstance(event, Message):
            pass  # на лишние сообщения молчим, чтобы не отвечать спамом на спам
        return None
