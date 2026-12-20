"""Тексты сайта на русском и узбекском (латиница). Узбекские стоит вычитать носителю языка.

Здесь только то, что пишем мы сами. Всё о мастере (имя, услуги, цены, адрес) берётся из базы.
"""

from __future__ import annotations

SUPPORTED = ("ru", "uz")

TEXTS: dict[str, dict[str, str]] = {
    # --- Общее -------------------------------------------------------------------------
    "nav_features": {"ru": "Возможности", "uz": "Imkoniyatlar"},
    "nav_how": {"ru": "Как это работает", "uz": "Qanday ishlaydi"},
    "nav_pricing": {"ru": "Тарифы", "uz": "Tariflar"},
    "nav_faq": {"ru": "Вопросы", "uz": "Savollar"},
    "connect": {"ru": "Подключиться", "uz": "Ulanish"},
    "footer_note": {
        "ru": "Онлайн-запись к барберам в Telegram. Ташкент, Узбекистан.",
        "uz": "Telegram orqali barberlarga onlayn yozilish. Toshkent, O‘zbekiston.",
    },
    # --- Главная: первый экран ---------------------------------------------------------
    "meta_title": {
        "ru": "BarberOS — онлайн-запись к барберу в Telegram",
        "uz": "BarberOS — Telegram orqali barberga onlayn yozilish",
    },
    "meta_description": {
        "ru": "Клиент записывается за минуту прямо в Telegram, бот напоминает о визите, а мастер видит календарь, клиентов и деньги в одном кабинете.",
        "uz": "Mijoz Telegramning o‘zida bir daqiqada yoziladi, bot tashrifni eslatadi, barber esa kalendar, mijozlar va pulni bitta kabinetda ko‘radi.",
    },
    "hero_title": {
        "ru": "Запись к барберу — прямо в Telegram",
        "uz": "Barberga yozilish — to‘g‘ridan-to‘g‘ri Telegramda",
    },
    "hero_text": {
        "ru": "Клиент нажимает вашу ссылку, выбирает услугу и время — и он записан. Ничего не нужно скачивать. "
        "Бот сам напомнит о визите, а вы видите календарь, клиентов и деньги в одном кабинете.",
        "uz": "Mijoz havolangizni bosadi, xizmat va vaqtni tanlaydi — va yozildi. Hech narsa yuklab olish shart emas. "
        "Bot tashrifni o‘zi eslatadi, siz esa kalendar, mijozlar va pulni bitta kabinetda ko‘rasiz.",
    },
    "hero_secondary": {"ru": "Как это работает", "uz": "Qanday ishlaydi"},
    "hero_point_1": {"ru": "Работает внутри Telegram", "uz": "Telegram ichida ishlaydi"},
    "hero_point_2": {"ru": "Русский и узбекский", "uz": "Rus va o‘zbek tillarida"},
    "hero_point_3": {"ru": "Напоминания за 24 и 2 часа", "uz": "24 va 2 soat oldin eslatma"},
    # Экраны в телефоне — пример, а не настоящие данные (подписано на макете).
    "phone_sample": {"ru": "пример", "uz": "namuna"},
    "phone_service": {"ru": "Стрижка", "uz": "Soch olish"},
    "phone_service_2": {"ru": "Стрижка + борода", "uz": "Soch + soqol"},
    "phone_book": {"ru": "Записаться", "uz": "Yozilish"},
    "phone_pick_time": {"ru": "Выберите время", "uz": "Vaqtni tanlang"},
    "phone_booked": {"ru": "Вы записаны", "uz": "Siz yozildingiz"},
    "phone_master": {"ru": "ваш мастер", "uz": "sizning Barberingiz"},
    "phone_reminder": {"ru": "Завтра ждём вас. Получится прийти?", "uz": "Ertaga sizni kutamiz. Kela olasizmi?"},
    "phone_coming": {"ru": "Приду", "uz": "Kelaman"},
    "phone_cant": {"ru": "Не смогу", "uz": "Kela olmayman"},
    "phone_min": {"ru": "мин", "uz": "daq"},
    # --- Как это работает ---------------------------------------------------------------
    "how_title": {"ru": "Три шага от ссылки до визита", "uz": "Havoladan tashrifgacha uch qadam"},
    "how_1_title": {"ru": "Вы ставите ссылку", "uz": "Siz havolani joylaysiz"},
    "how_1_text": {
        "ru": "В профиль Instagram, в Telegram или на визитку. У каждого мастера своя страница: barberos.uz/ваше_имя.",
        "uz": "Instagram profiliga, Telegramga yoki vizitkaga. Har bir barberning o‘z sahifasi bor: barberos.uz/ismingiz.",
    },
    "how_2_title": {"ru": "Клиент записывается", "uz": "Mijoz yoziladi"},
    "how_2_text": {
        "ru": "Открывает бота, выбирает услугу и свободное время. Занятое время клиент просто не увидит — двойной записи не будет.",
        "uz": "Botni ochadi, xizmat va bo‘sh vaqtni tanlaydi. Band vaqtni mijoz ko‘rmaydi — ikki marta yozilish bo‘lmaydi.",
    },
    "how_3_title": {"ru": "Бот напоминает", "uz": "Bot eslatadi"},
    "how_3_text": {
        "ru": "За сутки спросит «Получится прийти?», за 2 часа пришлёт адрес, маршрут и такси. Вы заранее знаете, кто не придёт.",
        "uz": "Bir kun oldin «Kela olasizmi?» deb so‘raydi, 2 soat oldin manzil, yo‘nalish va taksini yuboradi. Kim kelmasligini oldindan bilasiz.",
    },
    # --- Возможности --------------------------------------------------------------------
    "features_title": {"ru": "Всё, что нужно мастеру", "uz": "Barberga kerak bo‘lgan hamma narsa"},
    "features_lead": {
        "ru": "Один бот для клиентов и кабинет для вас — в том же Telegram, которым вы и так пользуетесь каждый день.",
        "uz": "Mijozlar uchun bitta bot va siz uchun kabinet — har kuni foydalanadigan Telegramning o‘zida.",
    },
    "f_booking_title": {"ru": "Запись круглосуточно", "uz": "Kecha-kunduz yozilish"},
    "f_booking_text": {
        "ru": "Клиенты записываются ночью и в выходные, пока вы работаете или отдыхаете.",
        "uz": "Mijozlar tunda va dam olish kunlari ham yoziladi — siz ishlayotganingizda yoki dam olayotganingizda.",
    },
    "f_reminders_title": {"ru": "Напоминания с ответом", "uz": "Javobli eslatmalar"},
    "f_reminders_text": {
        "ru": "Клиент отвечает «Приду» или «Не смогу». Если не сможет — может сам перенести запись.",
        "uz": "Mijoz «Kelaman» yoki «Kela olmayman» deb javob beradi. Kela olmasa — yozuvni o‘zi ko‘chirishi mumkin.",
    },
    "f_card_title": {"ru": "Карточка записи", "uz": "Yozuv kartochkasi"},
    "f_card_text": {
        "ru": "После записи клиент получает картинку с датой, временем и мастером — она закреплена в чате.",
        "uz": "Yozilgandan keyin mijoz sana, vaqt va barber ko‘rsatilgan rasmni oladi — u chatda qadab qo‘yiladi.",
    },
    "f_calendar_title": {"ru": "Календарь и клиенты", "uz": "Kalendar va mijozlar"},
    "f_calendar_text": {
        "ru": "Все записи по дням, история каждого клиента, запись по телефону — в пару касаний.",
        "uz": "Kunlar bo‘yicha barcha yozuvlar, har bir mijoz tarixi, telefon orqali yozish — bir necha bosishda.",
    },
    "f_money_title": {"ru": "Деньги и аналитика", "uz": "Pul va tahlil"},
    "f_money_text": {
        "ru": "Доход за день, неделю и месяц, расходы, наличные и карта, неявки — без тетрадки.",
        "uz": "Kunlik, haftalik va oylik daromad, xarajatlar, naqd va karta, kelmaganlar — daftarsiz.",
    },
    "f_reviews_title": {"ru": "Оценки и отзывы", "uz": "Baholar va fikrlar"},
    "f_reviews_text": {
        "ru": "Через час после визита бот просит оценить мастера. Рейтинг виден клиентам.",
        "uz": "Tashrifdan bir soat o‘tib bot barberni baholashni so‘raydi. Reyting mijozlarga ko‘rinadi.",
    },
    "f_page_title": {"ru": "Страница для Instagram", "uz": "Instagram uchun sahifa"},
    "f_page_text": {
        "ru": "Ваши услуги, цены, адрес и кнопка записи. Открывается даже из встроенного браузера Instagram.",
        "uz": "Xizmatlaringiz, narxlar, manzil va yozilish tugmasi. Instagramning ichki brauzeridan ham ochiladi.",
    },
    # --- Тарифы -------------------------------------------------------------------------
    "pricing_title": {"ru": "Тарифы", "uz": "Tariflar"},
    "pricing_lead": {
        "ru": "Первые 14 дней — бесплатно, дальше — оплата за месяц. Клиенты пользуются ботом бесплатно.",
        "uz": "Dastlabki 14 kun — bepul, keyin — oylik to‘lov. Mijozlar botdan bepul foydalanadi.",
    },
    "per_month": {"ru": "в месяц", "uz": "oyiga"},
    "price_on_request": {"ru": "Цена — по запросу", "uz": "Narx — so‘rov bo‘yicha"},
    "plan_includes_all": {
        "ru": "Запись, напоминания, карточка записи, кабинет, финансы, отзывы, страница мастера",
        "uz": "Yozilish, eslatmalar, yozuv kartochkasi, kabinet, moliya, fikrlar, barber sahifasi",
    },
    "plan_shop_barbers": {
        "ru": "5 мастеров включены, каждый следующий — 35 000 сум в месяц",
        "uz": "5 ta barber kiritilgan, har bir keyingisi — oyiga 35 000 so‘m",
    },
    # --- Вопросы ------------------------------------------------------------------------
    "faq_title": {"ru": "Частые вопросы", "uz": "Ko‘p beriladigan savollar"},
    "faq_1_q": {"ru": "Клиенту нужно что-то скачивать?", "uz": "Mijoz biror narsa yuklab olishi kerakmi?"},
    "faq_1_a": {
        "ru": "Нет. Всё работает внутри Telegram: клиент нажимает ссылку, делится номером телефона и записывается.",
        "uz": "Yo‘q. Hammasi Telegram ichida ishlaydi: mijoz havolani bosadi, telefon raqamini ulashadi va yoziladi.",
    },
    "faq_2_q": {"ru": "Как подключиться?", "uz": "Qanday ulanish mumkin?"},
    "faq_2_a": {
        "ru": "Напишите нам в Telegram. Мы пришлём приглашение, вы заполните услуги и график — и можно ставить ссылку.",
        "uz": "Bizga Telegramda yozing. Taklif yuboramiz, siz xizmatlar va ish jadvalini to‘ldirasiz — va havolani joylash mumkin.",
    },
    "faq_3_q": {"ru": "Что, если клиент не придёт?", "uz": "Mijoz kelmasa-chi?"},
    "faq_3_a": {
        "ru": "За сутки бот спросит клиента, придёт ли он. Ответ «Не смогу» сразу приходит вам. Неявки видны в истории клиента.",
        "uz": "Bir kun oldin bot mijozdan keladimi-yo‘qmi so‘raydi. «Kela olmayman» javobi darhol sizga keladi. Kelmaganlar mijoz tarixida ko‘rinadi.",
    },
    "faq_4_q": {
        "ru": "Клиент может перенести или отменить запись?",
        "uz": "Mijoz yozuvni ko‘chira yoki bekor qila oladimi?",
    },
    "faq_4_a": {
        "ru": "Да: перенести один раз не позже чем за 12 часов, отменить — не позже чем за 24 часа. Вы сами можете переносить и отменять без ограничений.",
        "uz": "Ha: bir marta, kamida 12 soat oldin ko‘chirish; kamida 24 soat oldin bekor qilish mumkin. Siz esa cheklovsiz ko‘chira va bekor qila olasiz.",
    },
    "faq_5_q": {"ru": "На каком языке работает бот?", "uz": "Bot qaysi tilda ishlaydi?"},
    "faq_5_a": {
        "ru": "На русском и узбекском. Каждый клиент выбирает свой язык.",
        "uz": "Rus va o‘zbek tillarida. Har bir mijoz o‘z tilini tanlaydi.",
    },
    "cta_title": {
        "ru": "Готовы принимать записи в Telegram?",
        "uz": "Telegramda yozuvlarni qabul qilishga tayyormisiz?",
    },
    "cta_text": {
        "ru": "Напишите нам — подключим и поможем настроить услуги и график.",
        "uz": "Bizga yozing — ulaymiz va xizmatlar hamda ish jadvalini sozlashga yordam beramiz.",
    },
    # --- Страница мастера ----------------------------------------------------------------
    "barber_meta_title": {"ru": "{name} — запись онлайн в Telegram", "uz": "{name} — Telegram orqali onlayn yozilish"},
    "barber_meta_description": {
        "ru": "Услуги, цены и свободное время мастера {name}. Запись за минуту в Telegram.",
        "uz": "{name} barberining xizmatlari, narxlari va bo‘sh vaqti. Telegramda bir daqiqada yozilish.",
    },
    "shop_meta_title": {
        "ru": "{name} — барбершоп, запись в Telegram",
        "uz": "{name} — barbershop, Telegramda yozilish",
    },
    "shop_meta_description": {
        "ru": "Мастера барбершопа {name}, цены и свободное время. Запись за минуту в Telegram.",
        "uz": "{name} barbershopi barberlari, narxlar va bo‘sh vaqt. Telegramda bir daqiqada yozilish.",
    },
    "shop_barbers": {"ru": "Мастера", "uz": "Barberlar"},
    "shop_no_barbers": {"ru": "Скоро здесь появятся мастера.", "uz": "Tez orada bu yerda barberlar paydo bo‘ladi."},
    "price_from": {"ru": "от {value}", "uz": "{value} dan"},
    "book_in_telegram": {"ru": "Записаться в Telegram", "uz": "Telegramda yozilish"},
    "copy_link": {"ru": "Скопировать ссылку", "uz": "Havolani nusxalash"},
    "copied": {"ru": "Ссылка скопирована", "uz": "Havola nusxalandi"},
    "services": {"ru": "Услуги", "uz": "Xizmatlar"},
    "no_services": {"ru": "Мастер ещё не добавил услуги.", "uz": "Barber hali xizmatlarni qo‘shmagan."},
    "where": {"ru": "Где находится", "uz": "Qayerda joylashgan"},
    "route": {"ru": "Маршрут", "uz": "Yo‘nalish"},
    "taxi": {"ru": "Вызвать такси", "uz": "Taksi chaqirish"},
    "schedule": {"ru": "График работы", "uz": "Ish jadvali"},
    "day_off": {"ru": "выходной", "uz": "dam olish"},
    "break": {"ru": "перерыв", "uz": "tanaffus"},
    "reviews": {"ru": "Отзывы", "uz": "Fikrlar"},
    "rating_count": {"ru": "оценок: {n}", "uz": "baholar: {n}"},
    "rules": {
        "ru": "Перенести запись можно один раз, не позже чем за 12 часов; отменить — не позже чем за 24 часа.",
        "uz": "Yozuvni bir marta, kamida 12 soat oldin ko‘chirish; kamida 24 soat oldin bekor qilish mumkin.",
    },
    "inapp_title": {"ru": "Открываете из Instagram?", "uz": "Instagramdan ochyapsizmi?"},
    "inapp_text": {
        "ru": "Встроенный браузер Instagram иногда не открывает Telegram. Нажмите кнопку ниже, а если ничего не произошло — "
        "откройте меню (три точки в правом верхнем углу) и выберите «Открыть во внешнем браузере».",
        "uz": "Instagramning ichki brauzeri ba’zan Telegramni ochmaydi. Pastdagi tugmani bosing, agar hech narsa bo‘lmasa — "
        "menyuni oching (yuqori o‘ng burchakdagi uchta nuqta) va «Tashqi brauzerda ochish»ni tanlang.",
    },
    "open_telegram": {"ru": "Открыть Telegram", "uz": "Telegramni ochish"},
    "made_with": {"ru": "Онлайн-запись работает на BarberOS", "uz": "Onlayn yozilish BarberOS’da ishlaydi"},
    "not_found_title": {"ru": "Страница не найдена", "uz": "Sahifa topilmadi"},
    "not_found_text": {
        "ru": "Возможно, мастер сменил адрес страницы или временно не принимает записи.",
        "uz": "Ehtimol, barber sahifa manzilini o‘zgartirgan yoki vaqtincha yozuv qabul qilmayapti.",
    },
    "to_home": {"ru": "На главную", "uz": "Bosh sahifaga"},
}

WEEKDAYS = {
    "ru": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
    "uz": ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"],
}


def pick_language(requested: str | None) -> str:
    return requested if requested in SUPPORTED else "ru"


def texts_for(lang: str) -> dict[str, str]:
    """Все тексты на одном языке — для шаблона: {{ t.hero_title }}."""
    return {key: variants.get(lang) or variants["ru"] for key, variants in TEXTS.items()}
