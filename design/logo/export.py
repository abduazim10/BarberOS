"""Выгрузить PNG-файлы логотипа из того же кода, которым сервер рисует знак (apps/core/brand.py).

Запуск из корня проекта:  python design/logo/export.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))

from apps.core.brand import GOLD, INK, icon_image, mark_image  # noqa: E402

OUTPUT = HERE / "png"
OUTPUT.mkdir(exist_ok=True)

files = {
    # Аватар бота для @BotFather: квадрат 640×640, Telegram сам покажет его кругом.
    "barberos-avatar-640.png": icon_image(640, rounded=False, mark_share=0.74),
    # Иконки сайта и приложения.
    "barberos-icon-512.png": icon_image(512, rounded=True, mark_share=0.66),
    "barberos-icon-192.png": icon_image(192, rounded=True, mark_share=0.66),
    "apple-touch-icon-180.png": icon_image(180, rounded=False, mark_share=0.66),
    # Знак без фона — для макетов, Instagram и презентаций.
    "barberos-mark-gold-1024.png": mark_image(1024, GOLD),
    "barberos-mark-ink-1024.png": mark_image(1024, INK),
}
for name, image in files.items():
    image.save(OUTPUT / name, optimize=True)
    print(OUTPUT / name)
