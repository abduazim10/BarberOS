"""Картинка «Вы записаны» для чата клиента (раздел 3.7, решение D39).

Рисуется воркером в момент отправки, поэтому в ней всегда актуальные дата, время и мастер.
Цвета и формы — из интерфейса, который выбрал мастер (D66): «Ночь», «День», «Рассвет» или «Нюд».

    ┌──────────────────────────────────────────────────────────┐
    │ S SalonOS                        ┌──────────────────┐   │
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
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from apps.booking.models import Appointment
from apps.bot.texts import t
from apps.core.brand import mark_image
from apps.workspaces.models import Theme, Workspace, WorkspacePhoto

from .appointments import MONTHS, WEEKDAYS_FULL

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1200, 630  # пропорции превью Telegram: картинка видна целиком, без обрезки
PADDING = 64
PHOTO_SIZE = 200

Color = tuple[int, int, int]


@dataclass(frozen=True)
class CardStyle:
    """Карточка в интерфейсе мастера (D66): цвета и формы те же, что у вида в miniapp/src/styles.css."""

    background: Color
    surface: Color
    border: Color
    text: Color
    text_2: Color
    avatar: Color  # круг или плашка с буквой, когда у мастера нет фото
    service: Color
    photo_radius: int
    title_font: str = "bold"
    lights: tuple[tuple[tuple[int, int, int, int], Color], ...] = ()  # мягкие пятна света: (овал, цвет)


STYLES = {
    Theme.NIGHT: CardStyle(
        background=(18, 19, 21),
        surface=(28, 30, 33),
        border=(28, 30, 33),
        text=(255, 255, 255),
        text_2=(169, 173, 181),
        avatar=(51, 54, 59),
        service=(255, 255, 255),
        photo_radius=20,
    ),
    Theme.DAY: CardStyle(
        background=(241, 241, 239),
        surface=(255, 255, 255),
        border=(255, 255, 255),
        text=(26, 26, 25),
        text_2=(99, 99, 95),
        avatar=(232, 232, 229),
        service=(26, 26, 25),
        photo_radius=30,
    ),
    Theme.DAWN: CardStyle(
        background=(248, 230, 234),
        surface=(253, 246, 247),
        border=(253, 246, 247),
        text=(28, 21, 32),
        text_2=(102, 93, 107),
        avatar=(230, 211, 243),
        service=(28, 21, 32),
        photo_radius=PHOTO_SIZE // 2,
        lights=(((-400, -420, 700, 460), (228, 212, 245)), ((420, 240, 1500, 1000), (251, 222, 199))),
    ),
    Theme.NUDE: CardStyle(
        background=(248, 244, 241),
        surface=(255, 255, 255),
        border=(233, 223, 217),
        text=(47, 35, 32),
        text_2=(116, 98, 92),
        avatar=(243, 221, 212),
        service=(154, 74, 60),
        photo_radius=16,
        title_font="serif",
    ),
}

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
    "serif": [
        FONTS_DIR / "Prata-Regular.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
        Path("C:/Windows/Fonts/georgia.ttf"),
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
    """Картинка карточки записи в JPEG, в интерфейсе мастера. Вызывать в контексте его workspace (нужно фото)."""
    lang = lang if lang in MONTHS else "ru"
    style = STYLES[Theme(workspace.theme or Theme.NIGHT)]  # вид ещё не выбран — «Ночь», как в приложении
    image = Image.new("RGB", (WIDTH, HEIGHT), style.background)
    for oval, color in style.lights:
        _draw_light(image, oval, color)
    draw = ImageDraw.Draw(image)
    _draw_brand(image, draw, style)
    _draw_when(draw, style, appointment, workspace, lang)
    _draw_master_panel(image, draw, style, appointment, workspace, lang)

    output = io.BytesIO()
    image.save(output, format="JPEG", quality=90)
    return output.getvalue()


def _draw_light(image: Image.Image, oval: tuple[int, int, int, int], color: Color) -> None:
    light = Image.new("L", (WIDTH, HEIGHT), 0)
    ImageDraw.Draw(light).ellipse(oval, fill=255)
    image.paste(Image.new("RGB", (WIDTH, HEIGHT), color), (0, 0), light.filter(ImageFilter.GaussianBlur(160)))


def _draw_brand(image: Image.Image, draw: ImageDraw.ImageDraw, style: CardStyle) -> None:
    """Знак и надпись «SalonOS» в левом верхнем углу."""
    size = 52
    mark = mark_image(size, style.text)
    image.paste(mark, (PADDING - 8, PADDING - 12), mark)  # прозрачность знака — маска вставки
    position = (PADDING - 8 + size + 6, PADDING - 12 + size // 2)
    draw.text(position, "SalonOS", font=_font("bold", 30), fill=style.text, anchor="lm")


def _draw_when(
    draw: ImageDraw.ImageDraw, style: CardStyle, appointment: Appointment, workspace: Workspace, lang: str
) -> None:
    tz = ZoneInfo(workspace.timezone)
    start, end = appointment.start_at.astimezone(tz), appointment.end_at.astimezone(tz)

    day_font = _font(style.title_font, 190)
    day = f"{start.day}"
    day_top, baseline = 150, 344
    draw.text((PADDING - 8, baseline), day, font=day_font, fill=style.text, anchor="ls")
    side_x = PADDING + draw.textlength(day, font=day_font) + 24
    month = MONTHS[lang][start.month - 1]
    draw.text((side_x, day_top + 52), month, font=_font(style.title_font, 46), fill=style.text)
    weekday = WEEKDAYS_FULL[lang][start.weekday()]
    draw.text((side_x, day_top + 112), weekday, font=_font("regular", 34), fill=style.text_2)

    draw.text((PADDING, 450), f"{start:%H:%M} — {end:%H:%M}", font=_font(style.title_font, 72), fill=style.text)


def _draw_master_panel(
    image: Image.Image,
    draw: ImageDraw.ImageDraw,
    style: CardStyle,
    appointment: Appointment,
    workspace: Workspace,
    lang: str,
) -> None:
    left, top, right, bottom = 760, PADDING, WIDTH - PADDING, HEIGHT - PADDING
    draw.rounded_rectangle((left, top, right, bottom), radius=36, fill=style.surface, outline=style.border, width=2)
    center_x = (left + right) // 2

    photo_box = (center_x - PHOTO_SIZE // 2, top + 40)
    photo = _master_photo(workspace, PHOTO_SIZE)
    if photo is None:
        photo = Image.new("RGB", (PHOTO_SIZE, PHOTO_SIZE), style.avatar)
        initial = (workspace.display_name.strip()[:1] or "S").upper()
        middle = (PHOTO_SIZE // 2, PHOTO_SIZE // 2)
        ImageDraw.Draw(photo).text(middle, initial, font=_font(style.title_font, 84), fill=style.text, anchor="mm")
    image.paste(photo, photo_box, _rounded_mask(PHOTO_SIZE, style.photo_radius))

    max_width = right - left - 48
    name_y = top + 40 + PHOTO_SIZE + 28
    name = _fit(draw, workspace.display_name, style.title_font, 38, max_width)
    _centered(draw, name, center_x, name_y, style.title_font, 38, style.text)
    _centered(draw, t("card_image_master", lang), center_x, name_y + 52, "regular", 26, style.text_2)

    divider_y = name_y + 104
    draw.line((left + 40, divider_y, right - 40, divider_y), fill=_between(style.surface, style.text_2), width=2)
    service = _fit(draw, appointment.service_name, "bold", 30, max_width)
    _centered(draw, service, center_x, divider_y + 30, "bold", 30, style.service)


def _between(back: Color, front: Color) -> Color:
    """Тонкая линия: пятая часть пути от фона к тексту."""
    return (
        back[0] + (front[0] - back[0]) // 5,
        back[1] + (front[1] - back[1]) // 5,
        back[2] + (front[2] - back[2]) // 5,
    )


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


def _rounded_mask(size: int, radius: int) -> Image.Image:
    """Маска со скруглёнными углами; рисуем крупнее и уменьшаем, чтобы край был гладким."""
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1), radius=radius * 4, fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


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
