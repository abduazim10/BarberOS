"""Знак BarberOS — барберский столб (решение D43) — для картинок, которые рисует сервер.

Геометрия та же, что в design/logo/barberos-mark.svg (сетка 100×100): колпачки сверху и снизу,
корпус с обводкой и косые полосы внутри. Рисуем с запасом по разрешению и уменьшаем —
так края получаются гладкими (у Pillow нет сглаживания фигур).
"""

from __future__ import annotations

import math

from PIL import Image, ImageChops, ImageDraw

GOLD = (217, 174, 115)
INK = (20, 18, 16)
BACKGROUND = (11, 11, 12)

SUPERSAMPLE = 4
_STRIPE_OFFSETS = (30, 47, 64, 81, 98, 115)  # прямые от (20, c) до (80, c − 40)
_STRIPE_WIDTH = 7
_OUTLINE_WIDTH = 5


def mark_image(size: int, color: tuple[int, int, int] = GOLD) -> Image.Image:
    """Знак size×size на прозрачном фоне (RGBA)."""
    big = size * SUPERSAMPLE
    scale = big / 100

    def box(x: float, y: float, w: float, h: float) -> tuple[float, float, float, float]:
        return (x * scale, y * scale, (x + w) * scale, (y + h) * scale)

    shape = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(shape)
    for top in (8, 84):  # колпачки
        draw.rounded_rectangle(box(24, top, 52, 8), radius=4 * scale, fill=255)
    # Корпус: внешний контур минус внутренний — обводка толщиной 5.
    half = _OUTLINE_WIDTH / 2
    draw.rounded_rectangle(
        box(31 - half, 21 - half, 38 + _OUTLINE_WIDTH, 58 + _OUTLINE_WIDTH), radius=(7 + half) * scale, fill=255
    )
    draw.rounded_rectangle(
        box(31 + half, 21 + half, 38 - _OUTLINE_WIDTH, 58 - _OUTLINE_WIDTH), radius=(7 - half) * scale, fill=0
    )

    # Полосы рисуем отдельно и оставляем только внутри корпуса.
    stripes = Image.new("L", (big, big), 0)
    stripes_draw = ImageDraw.Draw(stripes)
    for offset in _STRIPE_OFFSETS:
        stripes_draw.polygon(_thick_line((20, offset), (80, offset - 40), _STRIPE_WIDTH, scale), fill=255)
    inside = Image.new("L", (big, big), 0)
    ImageDraw.Draw(inside).rounded_rectangle(box(33.5, 23.5, 33, 53), radius=4.5 * scale, fill=255)
    shape = ImageChops.lighter(shape, ImageChops.multiply(stripes, inside))

    alpha = shape.resize((size, size), Image.Resampling.LANCZOS)
    result = Image.new("RGBA", (size, size), (*color, 0))
    result.putalpha(alpha)
    return result


def icon_image(size: int, *, rounded: bool, mark_share: float) -> Image.Image:
    """Знак на тёмном фоне: квадрат (аватар бота, Telegram сам обрежет в круг) или скруглённая иконка."""
    big = size * SUPERSAMPLE
    background = Image.new("L", (big, big), 0)
    radius = big * 0.22 if rounded else 0
    ImageDraw.Draw(background).rounded_rectangle((0, 0, big - 1, big - 1), radius=radius, fill=255)
    image = Image.new("RGBA", (size, size), (*BACKGROUND, 0))
    image.putalpha(background.resize((size, size), Image.Resampling.LANCZOS))
    mark_size = round(size * mark_share)
    offset = (size - mark_size) // 2
    image.alpha_composite(mark_image(mark_size), (offset, offset))
    return image


def _thick_line(
    start: tuple[float, float], end: tuple[float, float], width: float, scale: float
) -> list[tuple[float, float]]:
    """Прямоугольник вдоль отрезка — «толстая линия» с ровными концами."""
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1)
    nx, ny = -(y2 - y1) / length * width / 2, (x2 - x1) / length * width / 2
    corners = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
    return [(x * scale, y * scale) for x, y in corners]
