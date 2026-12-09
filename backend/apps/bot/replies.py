"""Ответ бота в виде простых данных, без привязки к aiogram.

Сценарии (flows.py) возвращают список Reply, а handlers.py превращает его
в сообщения Telegram. Так логику легко читать и тестировать без Telegram.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ButtonKind(Enum):
    CALLBACK = "callback"  # кнопка под сообщением, нажатие приходит боту
    URL = "url"  # обычная ссылка
    WEB_APP = "web_app"  # открывает Mini App


@dataclass(frozen=True)
class Button:
    text: str
    kind: ButtonKind
    value: str  # callback_data, адрес ссылки или адрес Mini App


@dataclass(frozen=True)
class Reply:
    text: str
    # Ряды inline-кнопок под сообщением.
    buttons: list[list[Button]] = field(default_factory=list)
    # Показать кнопку клавиатуры «Отправить мой контакт».
    request_contact_button: str = ""
    # Убрать клавиатуру с кнопкой контакта (после того как контакт получен).
    remove_keyboard: bool = False
    # Кому отправить. None — в тот же чат, откуда пришло сообщение.
    # Пример: уведомить барбера, что клиент подключился по его ссылке.
    chat_id: int | None = None


def callback(text: str, data: str) -> Button:
    return Button(text=text, kind=ButtonKind.CALLBACK, value=data)


def link(text: str, url: str) -> Button:
    return Button(text=text, kind=ButtonKind.URL, value=url)


def web_app(text: str, url: str) -> Button:
    return Button(text=text, kind=ButtonKind.WEB_APP, value=url)
