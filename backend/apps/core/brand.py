"""Знак SalonOS — «Прядь»: буква S из двух прядей волос (решение D65) — для картинок, которые рисует сервер.

MARK_PATH — единственный источник формы (сетка 100×100). Тот же путь лежит в спрайте сайта, в приложении
и в SVG-файлах; совпадение проверяет тест. Рисуем с запасом по разрешению и уменьшаем —
так края получаются гладкими (у Pillow нет сглаживания фигур).
"""

from __future__ import annotations

import re

from PIL import Image, ImageDraw

GOLD = (217, 174, 115)
INK = (20, 18, 16)
WHITE = (255, 255, 255)
BACKGROUND = (18, 19, 21)

SUPERSAMPLE = 4
_CURVE_STEPS = 24

MARK_PATH = (
    "M57.15 17.16C56.71 17.03 56.24 16.9 55.89 16.74C55.01 16.32 54.24 15.93 53.47 15.6C51.47 14.76 49.56"
    " 14.34 47.77 14.3C44.35 14.23 41.51 15.56 39.68 17.37C37.49 19.54 36.7 22.33 36.9 24.8C37.09 27.26 3"
    "8.19 29.46 39.9 31.3C41.61 33.13 43.93 34.63 47.12 35.82C50.32 37.01 55.61 37.67 62.17 40.49C68.73 4"
    "3.31 75.38 48.22 79.58 55.14C83.78 62.06 85.32 70.94 83.05 78.84C80.77 86.75 74.62 93.35 67.31 95.83"
    "C61.21 97.89 54.5 97.07 49.69 93.99C47.18 92.38 45.16 90.21 43.97 87.74C43.52 86.8 43.17 85.81 43.04"
    " 84.77C43 84.35 43.1 83.86 43.17 83.39L43.17 83.39C43.32 83.72 43.45 84.05 43.63 84.36C44.07 85.14 4"
    "4.61 85.86 45.2 86.54C46.74 88.31 48.73 89.73 50.94 90.65C55.19 92.44 60.28 92.31 64.58 90.32C69.74 "
    "87.92 73.61 82.87 74.82 77.22C76.03 71.56 74.63 65.47 71.43 60.68C68.22 55.89 63.35 52.42 58.16 50.3"
    "C52.98 48.18 47.64 47.5 43.05 45.6C38.46 43.69 34.37 40.73 31.68 36.74C28.99 32.75 27.78 27.76 28.69"
    " 23.05C29.61 18.35 32.69 14.03 37.04 11.81C40.67 9.96 45.11 9.61 49.08 10.99C51.15 11.71 53.08 12.89"
    " 54.71 14.42C55.34 15.01 55.93 15.66 56.48 16.34C56.7 16.61 56.92 16.89 57.15 17.16ZM57.15 17.16C57."
    "01 16.83 56.89 16.49 56.72 16.18C56.3 15.39 55.79 14.64 55.22 13.94C53.74 12.12 51.8 10.64 49.62 9.6"
    "4C45.42 7.72 40.33 7.68 35.97 9.54C30.73 11.78 26.71 16.72 25.34 22.34C23.98 27.96 25.23 34.1 28.32 "
    "38.96C31.41 43.83 36.23 47.4 41.38 49.59C46.54 51.79 51.91 52.47 56.53 54.31C61.15 56.15 65.3 59.02 "
    "68.09 62.94C70.89 66.86 72.23 71.82 71.46 76.55C70.69 81.29 67.75 85.7 63.47 88.06C59.9 90.04 55.47 "
    "90.54 51.45 89.29C49.36 88.64 47.39 87.53 45.7 86.05C45.05 85.48 44.44 84.86 43.87 84.19C43.64 83.93"
    " 43.4 83.66 43.17 83.39L43.17 83.39C43.62 83.52 44.1 83.63 44.46 83.79C45.35 84.18 46.14 84.55 46.93"
    " 84.85C48.97 85.64 50.91 85.99 52.7 85.96C56.16 85.9 58.97 84.46 60.74 82.55C62.86 80.27 63.53 77.41"
    " 63.23 74.93C62.93 72.44 61.73 70.27 59.94 68.48C58.15 66.69 55.77 65.26 52.53 64.12C49.28 62.97 43."
    "86 62.29 37.31 59.37C30.76 56.46 24.17 51.42 20.1 44.41C16.02 37.39 14.67 28.46 17.14 20.6C19.61 12."
    "73 25.93 6.27 33.33 3.99C39.49 2.09 46.19 3.09 50.93 6.33C53.39 8.01 55.35 10.25 56.47 12.76C56.9 13"
    ".73 57.22 14.72 57.31 15.78C57.35 16.2 57.23 16.69 57.15 17.16Z"
)


def mark_image(size: int, color: tuple[int, int, int] = GOLD) -> Image.Image:
    """Знак size×size на прозрачном фоне (RGBA)."""
    big = size * SUPERSAMPLE
    shape = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(shape)
    for outline in _outlines(MARK_PATH):
        draw.polygon([(x * big / 100, y * big / 100) for x, y in outline], fill=255)
    result = Image.new("RGBA", (size, size), (*color, 0))
    result.putalpha(shape.resize((size, size), Image.Resampling.LANCZOS))
    return result


def icon_image(size: int, *, rounded: bool, mark_share: float) -> Image.Image:
    """Белый знак на тёмном фоне: квадрат (аватар бота, Telegram сам обрежет в круг) или скруглённая иконка."""
    big = size * SUPERSAMPLE
    background = Image.new("L", (big, big), 0)
    radius = big * 0.22 if rounded else 0
    ImageDraw.Draw(background).rounded_rectangle((0, 0, big - 1, big - 1), radius=radius, fill=255)
    image = Image.new("RGBA", (size, size), (*BACKGROUND, 0))
    image.putalpha(background.resize((size, size), Image.Resampling.LANCZOS))
    mark_size = round(size * mark_share)
    offset = (size - mark_size) // 2
    image.alpha_composite(mark_image(mark_size, WHITE), (offset, offset))
    return image


def _outlines(path: str) -> list[list[tuple[float, float]]]:
    """Контуры SVG-пути точками. Понимает только команды нашего знака: M, L, C, Z."""
    outlines: list[list[tuple[float, float]]] = []
    for command, arguments in re.findall(r"([MLC])([^MLCZ]*)", path):
        numbers = [float(value) for value in arguments.split()]
        points = list(zip(numbers[::2], numbers[1::2], strict=True))
        if command == "M":
            outlines.append(points)
        elif command == "L":
            outlines[-1] += points
        else:
            (x0, y0), ((x1, y1), (x2, y2), (x3, y3)) = outlines[-1][-1], points
            for step in range(1, _CURVE_STEPS + 1):
                t = step / _CURVE_STEPS
                a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3
                outlines[-1].append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
    return outlines
