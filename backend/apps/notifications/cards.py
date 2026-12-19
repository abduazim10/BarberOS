"""Картинка «Вы записаны» для чата клиента (раздел 3.7, решение D39).

Рисуется воркером в момент отправки, поэтому в ней всегда актуальные дата, время и мастер.
Стиль — как в Mini App (раздел 13): тёмный фон, золото — единственный акцент.

    ┌──────────────────────────────────────────────────────────┐
    │ ▥ BarberOS                        ┌──────────────────┐   │
    │                                   │      (фото)      │   │
    │ 29  декабря                       │   Имя мастера    │   │
    │     воскресенье                   │   ваш мастер     │   │
    │                                   │ ──────────────── │   │
    │ 14:00 — 15:00                     │ Стрижка · 60 мин │   │
    │                                   └──────────────────┘   │
    └──────────────────────────────────────────────────────────┘

Шрифты: сначала Manrope из папки fonts/ рядом с этим файлом (так картинка одинакова на любом
сервере), затем системные шрифты с кириллицей. Без них — встроенный шрифт Pillow
(кириллицу он не рисует, поэтому файлы шрифтов нужно положить в fonts/ до запуска).
"""

from __future__ import annotations

import io
import logging
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from apps.booking.models import Appointment
from apps.bot.texts import t
from apps.core.brand import mark_image
from apps.workspaces.models import Workspace, WorkspacePhoto

from .appointments import MONTHS, WEEKDAYS_FULL

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1200, 630  # пропорции превью Telegram: картинка видна целиком, без обрезки
PADDING = 64

BACKGROUND = (11, 11, 12)
SURFACE = (21, 21, 23)
SURFACE_2 = (29, 29, 32)
BORDER = (42, 42, 46)
GOLD = (217, 174, 115)
ON_GOLD = (20, 18, 16)
TEXT = (244, 239, 231)
TEXT_2 = (179, 172, 162)
TEXT_3 = (140, 134, 126)

FONTS_DIR = Path(__file__).resolve().parent / "fonts"
# Где искать шрифт с кириллицей, по порядку: свой файл, Linux, Windows.
FONT_CANDIDATES = {
    "regular": [
        FONTS_DIR / "Manrope-Medium.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ],
    "bold": [
        FONTS_DIR / "Manrope-ExtraBold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ],
}


@lru_cache(maxsize=32)
def _font(weight: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES[weight]:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    logger.warning("Нет шрифта с кириллицей для карточки записи: положите Manrope в %s", FONTS_DIR)
    return ImageFont.load_default(size)


def render_booking_card(appointment: Appointment, workspace: Workspace, lang: str) -> bytes:
    """Картинка карточки записи в JPEG. Вызывать в контексте workspace барбера (нужно фото)."""
    lang = lang if lang in MONTHS else "ru"
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    _draw_glow(image)
    _draw_brand(image, draw)
    _draw_when(draw, appointment, workspace, lang)
    _draw_master_panel(image, draw, appointment, workspace, lang)

    output = io.BytesIO()
    image.save(output, format="JPEG", quality=90)
    return output.getvalue()


def _draw_glow(image: Image.Image) -> None:
    """Мягкое золотое свечение в левом верхнем углу — чтобы фон не был плоским."""
    glow = Image.new("L", (WIDTH, HEIGHT), 0)
    ImageDraw.Draw(glow).ellipse((-420, -520, 760, 420), fill=38)
    tint = Image.new("RGB", (WIDTH, HEIGHT), GOLD)
    image.paste(tint, (0, 0), glow.filter(ImageFilter.GaussianBlur(160)))


def _draw_brand(image: Image.Image, draw: ImageDraw.ImageDraw) -> None:
    """Знак (барберский столб) и надпись «BarberOS» в левом верхнем углу."""
    size = 52
    mark = mark_image(size)
    image.paste(mark, (PADDING - 8, PADDING - 12), mark)  # прозрачность знака — маска вставки
    font = _font("bold", 30)
    x, center_y = PADDING - 8 + size + 6, PADDING - 12 + size // 2
    draw.text((x, center_y), "Barber", font=font, fill=TEXT, anchor="lm")
    draw.text((x + draw.textlength("Barber", font=font), center_y), "OS", font=font, fill=GOLD, anchor="lm")


def _draw_when(draw: ImageDraw.ImageDraw, appointment: Appointment, workspace: Workspace, lang: str) -> None:
    tz = ZoneInfo(workspace.timezone)
    start, end = appointment.start_at.astimezone(tz), appointment.end_at.astimezone(tz)

    day_font = _font("bold", 190)
    day = str(start.day)
    day_top = 150
    draw.text((PADDING - 8, day_top), day, font=day_font, fill=GOLD)
    day_width = draw.textlength(day, font=day_font)
    side_x = PADDING + day_width + 24
    draw.text((side_x, day_top + 52), MONTHS[lang][start.month - 1], font=_font("bold", 46), fill=TEXT)
    draw.text((side_x, day_top + 112), WEEKDAYS_FULL[lang][start.weekday()], font=_font("regular", 34), fill=TEXT_2)

    draw.text((PADDING, 450), f"{start:%H:%M} — {end:%H:%M}", font=_font("bold", 72), fill=TEXT)


def _draw_master_panel(
    image: Image.Image, draw: ImageDraw.ImageDraw, appointment: Appointment, workspace: Workspace, lang: str
) -> None:
    left, top, right, bottom = 760, PADDING, WIDTH - PADDING, HEIGHT - PADDING
    draw.rounded_rectangle((left, top, right, bottom), radius=36, fill=SURFACE, outline=BORDER, width=2)
    center_x = (left + right) // 2

    avatar_size = 170
    avatar_box = (center_x - avatar_size // 2, top + 44)
    photo = _master_photo(workspace, avatar_size)
    if photo is not None:
        image.paste(photo, avatar_box, _circle_mask(avatar_size))
    else:
        x, y = avatar_box
        draw.ellipse((x, y, x + avatar_size, y + avatar_size), fill=GOLD)
        initial = (workspace.display_name.strip()[:1] or "B").upper()
        draw.text((center_x, y + avatar_size // 2), initial, font=_font("bold", 84), fill=ON_GOLD, anchor="mm")

    name_y = top + 44 + avatar_size + 30
    _centered(
        draw, _fit(draw, workspace.display_name, "bold", 38, right - left - 48), center_x, name_y, "bold", 38, TEXT
    )
    _centered(draw, t("card_image_master", lang), center_x, name_y + 50, "regular", 26, TEXT_3)

    divider_y = name_y + 100
    draw.line((left + 40, divider_y, right - 40, divider_y), fill=BORDER, width=2)
    service = _fit(draw, appointment.service_name, "bold", 30, right - left - 48)
    _centered(draw, service, center_x, divider_y + 30, "bold", 30, GOLD)


def _master_photo(workspace: Workspace, size: int) -> Image.Image | None:
    """Обложка барбера (первое фото), обрезанная в квадрат. Нет фото или файл не читается — None."""
    cover = WorkspacePhoto.objects.filter(workspace_id=workspace.id).first()
    if cover is None:
        return None
    try:
        with cover.image.open("rb") as file, Image.open(file) as source:
            return ImageOps.fit(source.convert("RGB"), (size, size))
    except (OSError, ValueError):
        logger.warning("Не удалось прочитать фото барбера для карточки записи", exc_info=True)
        return None


def _circle_mask(size: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    return mask


def _centered(
    draw: ImageDraw.ImageDraw, text: str, center_x: int, top: int, weight: str, size: int, fill: tuple[int, int, int]
) -> None:
    draw.text((center_x, top), text, font=_font(weight, size), fill=fill, anchor="mt")


def _fit(draw: ImageDraw.ImageDraw, text: str, weight: str, size: int, max_width: int) -> str:
    """Обрезать строку с «…», если она не помещается в панель."""
    font = _font(weight, size)
    if draw.textlength(text, font=font) <= max_width:
        return text
    while text and draw.textlength(text + "…", font=font) > max_width:
        text = text[:-1]
    return text.rstrip() + "…"
