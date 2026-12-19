"""Узбекская версия ролика: берёт video_build.py, меняет тексты и снимки экранов и собирает проект в ../barberos-ad-uz.

python video_build_uz.py
Тексты бота — дословно из apps/bot/texts.py (uz), экраны — p_*_uz.png и booking-card-uz.png.
"""

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "barberos-ad-uz"

# Порядок важен: длинные фразы раньше коротких.
TEXT = [
    # хук
    ("Клиенты пишут,", "Mijozlar yozyapti,"),
    ("а вы стрижёте?", "siz esa ishdasiz?"),
    ("Понедельник, 14 декабря", "Dushanba, 14 dekabr"),
    ('("Азиз", "Ака, сегодня есть окно?"', '("Aziz", "Aka, bugun bo‘sh vaqt bormi?"'),
    ('("Сардор", "Сколько стоит стрижка с бородой?"', '("Sardor", "Soch + soqol qancha turadi?"'),
    ('("Тимур", "На завтра в 18:00 можно?"', '("Temur", "Ertaga 18:00 ga bo‘ladimi?"'),
    ('("Бобур", "Вы до скольки работаете?"', '("Bobur", "Soat nechagacha ishlaysiz?"'),
    # запись
    ("Клиент записывается", "Mijoz o‘zi yoziladi"),
    ("сам — даже ночью", "hatto tunda ham"),
    ("Без звонков и переписки · в Telegram", "Qo‘ng‘iroq va yozishmalarsiz · Telegramda"),
    ("Бот прислал: «Вы записаны»", "Bot yubordi: «Siz yozildingiz»"),
    # напоминание (reminder_24h, btn_coming, btn_cant_come, reply_coming)
    ("Бот напоминает", "Bot o‘zi eslatadi"),
    ("о визите сам", "tashrif haqida"),
    ("И спрашивает: «Получится прийти?»", "Va so‘raydi: «Kela olasizmi?»"),
    ("Завтра ждём вас", "Ertaga sizni kutamiz"),
    ("Стрижка · мастер <b>AzimDev</b>", "Soch olish · barber <b>AzimDev</b>"),
    ("Ташкент, Чиланзар, 9-й квартал", "Toshkent, Chilonzor, 9-kvartal"),
    ("Получится прийти?", "Kela olasizmi?"),
    (">Приду<", ">Kelaman<"),
    (">Не смогу<", ">Kela olmayman<"),
    ("Спасибо! Мастер знает, что вы придёте. Ждём вас.", "Rahmat! Barber kelishingizni biladi. Sizni kutamiz."),
    ("<b>Вы записаны</b>", "<b>Siz yozildingiz</b>"),
    ("Барбер сразу видит ответ", "Barber javobni darhol ko‘radi"),
    ("<small>бот</small>", "<small>bot</small>"),
    # календарь (notify_new_appointment)
    ("Новая запись —", "Yangi yozuv —"),
    ("сразу в календаре", "darhol kalendarda"),
    ("Уведомление барберу в Telegram", "Barberga Telegramda xabar keladi"),
    ("Новая запись", "Yangi yozuv"),
    ("Тимур Ахмедов · Стрижка", "Temur Axmedov · Soch olish"),
    ("<span>сейчас</span>", "<span>hozir</span>"),
    # оценка (rating_request, rating_thanks)
    ("Оценка после визита", "Tashrifdan keyin"),
    ("и рейтинг на странице", "baho va reyting"),
    ("Клиенты видят 4,8 ★ ещё до записи", "Mijozlar 4,8 ★ ni yozilishdan oldin ko‘radi"),
    ("Как прошёл визит к мастеру <b>AzimDev</b>?", "<b>AzimDev</b> barberiga tashrif qanday o‘tdi?"),
    ("Стрижка · Ср, 23 декабря", "Soch olish · Ch, 23 dekabr"),
    ("Оцените одним касанием:", "Bir bosishda baholang:"),
    ("Спасибо за оценку!", "Baho uchun rahmat!"),
    ("Хотите добавить пару слов? Просто напишите их сообщением.", "Bir-ikki so‘z qo‘shmoqchimisiz? Shunchaki xabar yozing."),
    ("4,8 ★★★★★ · 69 оценок", "4,8 ★★★★★ · 69 ta baho"),
    # даты
    ("Ср, 23 декабря", "Ch, 23 dekabr"),
    ("21 декабря", "21 dekabr"),
    ("22 декабря", "22 dekabr"),
    ("23 декабря", "23 dekabr"),
    # деньги
    ("Деньги под контролем", "Pul nazorat ostida"),
    ("доход и прибыль", "daromad va foyda"),
    ("Средний чек, загрузка, повторные клиенты", "O‘rtacha chek, bandlik, qaytgan mijozlar"),
    ("Прибыль за ноябрь", "Noyabrdagi foyda"),
    ("<span>Доход</span>", "<span>Daromad</span>"),
    ("<span>Расходы</span>", "<span>Xarajatlar</span>"),
    ("<span>Средний чек</span>", "<span>O‘rtacha chek</span>"),
    (" сум", " so‘m"),
    # колесо
    ("А вы просто", "Siz esa shunchaki"),
    ("делаете своё дело", "ishingizni qilasiz"),
    ("Онлайн-запись 24/7", "Onlayn yozilish 24/7"),
    ("Напоминания за 24 и 2 часа", "24 va 2 soat oldin eslatma"),
    ("Без приложений — всё в Telegram", "Ilovasiz — hammasi Telegramda"),
    ("Русский и узбекский", "O‘zbek va rus tillarida"),
    ("Календарь, клиенты, финансы", "Kalendar, mijozlar, moliya"),
    # финал
    ("Онлайн-запись к барберу в Telegram", "Telegramda barberga onlayn yozilish"),
    ("14 дней бесплатно", "14 kun bepul"),
    ("Напишите — подключим", "Yozing — ulab beramiz"),
    # переменные Studio
    ('"label":"Фон"', '"label":"Fon"'),
    ('"label":"Текст"', '"label":"Matn"'),
    ('"label":"Акцент"', '"label":"Aksent"'),
    ('lang="ru"', 'lang="uz"'),
]
CODE = [
    # узбекские снимки и места касаний на них
    ("p_client_page.png", "p_client_page_uz.png"),
    ("p_services.png", "p_services_uz.png"),
    ("p_time0.png", "p_time0_uz.png"),
    ("p_client_time.png", "p_client_time_uz.png"),
    ("p_calendar.png", "p_calendar_uz.png"),
    ("p_finance.png", "p_finance_uz.png"),
    ("booking-card.png", "booking-card-uz.png"),
    ("screen_xy(195, 130)", "screen_xy(195, 145)"),
    ("screen_xy(332, 305)", "screen_xy(332, 283)"),
    # узбекские фразы длиннее — заголовок чуть мельче
    (".ttl .l { display: block; font-size: 84px;", ".ttl .l { display: block; font-size: 76px;"),
]

src = (HERE / "video_build.py").read_text(encoding="utf-8")
for a, b in CODE + TEXT:
    if a not in src:
        sys.exit(f"нет в video_build.py: {a!r}")
    src = src.replace(a, b)

# проект-копия: ассеты и настройки из русского, сцены пишет генератор
OUT.mkdir(exist_ok=True)
for name in ["hyperframes.json", "package.json", "CLAUDE.md", "AGENTS.md"]:
    shutil.copy2(HERE / name, OUT / name)
(OUT / "meta.json").write_text('{\n  "id": "barberos-ad-uz",\n  "name": "barberos-ad-uz"\n}\n', encoding="utf-8")
shutil.copytree(HERE / "assets", OUT / "assets", dirs_exist_ok=True)
(OUT / "compositions").mkdir(exist_ok=True)

sys.argv = ["video_build.py", str(OUT)]
exec(compile(src, "video_build_uz", "exec"), {"__name__": "__main__", "__file__": str(HERE / "video_build.py")})

# в кадре не должно остаться кириллицы (комментарии в <script> и CSS не в счёт — их там нет)
left = []
for f in [OUT / "index.html", *sorted((OUT / "compositions").glob("*.html"))]:
    text = f.read_text(encoding="utf-8")
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    left += [f"{f.name}: {m}" for m in re.findall(r"[^<>\"']*[А-Яа-яЁё][^<>\"']*", text)]
print("кириллица в кадре:", left or "нет")
