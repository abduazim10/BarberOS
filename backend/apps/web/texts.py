"""Тексты сайта на русском и узбекском (латиница). Узбекские стоит вычитать носителю языка.

Здесь только то, что пишем мы сами. Всё о мастере (имя, услуги, цены, адрес) берётся из базы.
"""

from __future__ import annotations

SUPPORTED = ("ru", "uz")

TEXTS: dict[str, dict[str, str]] = {
    # --- Общее -----------------------------------------------------------------------------
    "nav_label": {"ru": "Разделы", "uz": "Bo‘limlar"},
    "nav_how": {"ru": "Как это работает", "uz": "Qanday ishlaydi"},
    "nav_looks": {"ru": "Интерфейсы", "uz": "Ko‘rinishlar"},
    "nav_team": {"ru": "Салонам", "uz": "Salonlarga"},
    "nav_pricing": {"ru": "Тарифы", "uz": "Tariflar"},
    "nav_faq": {"ru": "Вопросы", "uz": "Savollar"},
    "connect": {"ru": "Подключиться", "uz": "Ulanish"},
    "footer_note": {
        "ru": "Онлайн-запись к мастерам в Telegram. Ташкент, Узбекистан.",
        "uz": "Telegram orqali masterlarga onlayn yozilish. Toshkent, O‘zbekiston.",
    },
    # --- Главная: первый экран -------------------------------------------------------------
    "meta_title": {
        "ru": "SalonOS — онлайн-запись к мастеру в Telegram",
        "uz": "SalonOS — Telegram orqali masterga onlayn yozilish",
    },
    "meta_description": {
        "ru": "Для барберов и салонов красоты: клиент записывается за минуту прямо в Telegram, бот напоминает о визите, а мастер видит календарь, клиентов и деньги в одном кабинете.",
        "uz": "Barberlar va go‘zallik salonlari uchun: mijoz Telegramning o‘zida bir daqiqada yoziladi, bot tashrifni eslatadi, master esa kalendar, mijozlar va pulni bitta kabinetda ko‘radi.",
    },
    "hero_title": {"ru": "Запись к\u00a0мастеру прямо в\u00a0Telegram", "uz": "Masterga yozilish Telegramning o‘zida"},
    "hero_text": {
        "ru": "Для барберов и салонов красоты. Клиент открывает вашу ссылку, выбирает услугу и время, а бот сам напоминает о визите.",
        "uz": "Barberlar va go‘zallik salonlari uchun. Mijoz havolangizni ochadi, xizmat va vaqtni tanlaydi, bot esa tashrifni o‘zi eslatadi.",
    },
    "hero_note": {"ru": "Первые 14 дней бесплатно", "uz": "Dastlabki 14 kun bepul"},
    # Примеры записей на первом экране и в чате, а не настоящие клиенты.
    "sample_1_master": {"ru": "Азиз Рахимов", "uz": "Aziz Rahimov"},
    "sample_1_service": {"ru": "Стрижка и борода", "uz": "Soch va soqol"},
    "sample_1_alt": {
        "ru": "Барбер ножницами оформляет бороду клиента",
        "uz": "Barber mijozning soqoliga shakl bermoqda",
    },
    "sample_2_master": {"ru": "Диана", "uz": "Diana"},
    "sample_2_service": {"ru": "Маникюр с покрытием", "uz": "Qoplamali manikyur"},
    "sample_2_alt": {"ru": "Мастер делает маникюр клиентке", "uz": "Master mijozga manikyur qilmoqda"},
    "sample_3_master": {"ru": "Лола Каримова", "uz": "Lola Karimova"},
    "sample_3_service": {"ru": "Укладка", "uz": "Soch turmaklash"},
    "sample_3_alt": {"ru": "Стилист завивает волосы клиентки", "uz": "Stilist mijozning sochini jingalak qilmoqda"},
    # --- Три шага и чат --------------------------------------------------------------------
    "how_title": {"ru": "Три шага от\u00a0ссылки до\u00a0визита", "uz": "Havoladan tashrifgacha uch qadam"},
    "how_1_title": {"ru": "Вы ставите ссылку", "uz": "Siz havolani joylaysiz"},
    "how_1_text": {
        "ru": "В профиль Instagram, в Telegram или на визитку. У каждого мастера своя страница с именем в адресе.",
        "uz": "Instagram profiliga, Telegramga yoki vizitkaga. Har bir masterning manzilida ismi yozilgan o‘z sahifasi bor.",
    },
    "how_2_title": {"ru": "Клиент записывается", "uz": "Mijoz yoziladi"},
    "how_2_text": {
        "ru": "Выбирает услугу и свободное время. Занятое время он просто не увидит, поэтому двойной записи не будет.",
        "uz": "Xizmat va bo‘sh vaqtni tanlaydi. Band vaqtni u ko‘rmaydi, shuning uchun ikki marta yozilish bo‘lmaydi.",
    },
    "how_3_title": {"ru": "Бот напоминает", "uz": "Bot eslatadi"},
    "how_3_text": {
        "ru": "За сутки спросит, придёт ли клиент, за 2 часа пришлёт адрес, маршрут и такси.",
        "uz": "Bir kun oldin mijoz kelishini so‘raydi, 2 soat oldin manzil, yo‘nalish va taksini yuboradi.",
    },
    "chat_bot": {"ru": "бот", "uz": "bot"},
    "chat_booked": {"ru": "Вы записаны", "uz": "Siz yozildingiz"},
    "chat_reminder": {"ru": "Завтра ждём вас. Получится прийти?", "uz": "Ertaga sizni kutamiz. Kela olasizmi?"},
    "chat_coming": {"ru": "Приду", "uz": "Kelaman"},
    "chat_cant": {"ru": "Не смогу", "uz": "Kela olmayman"},
    "chat_thanks": {
        "ru": "Спасибо! Мастер знает, что вы придёте. Ждём вас.",
        "uz": "Rahmat! Master kelishingizni biladi. Sizni kutamiz.",
    },
    "chat_soon": {
        "ru": "Скоро визит, через 2 часа. Юнусабад, 4-й квартал.",
        "uz": "Tez orada tashrif, 2 soatdan keyin. Yunusobod tumani.",
    },
    # --- Четыре интерфейса -----------------------------------------------------------------
    "looks_title": {
        "ru": "Четыре интерфейса. Мастер выбирает свой",
        "uz": "To‘rtta ko‘rinish. Master o‘zinikini tanlaydi",
    },
    "looks_text": {
        "ru": "Клиент видит тот же стиль на странице, при записи и на карточке «Вы записаны». Сменить его можно в настройках.",
        "uz": "Mijoz sahifada, yozilishda va «Siz yozildingiz» kartochkasida shu uslubni ko‘radi. Uni sozlamalarda almashtirish mumkin.",
    },
    "look_night": {"ru": "Ночь", "uz": "Tun"},
    "look_day": {"ru": "День", "uz": "Kun"},
    "look_dawn": {"ru": "Рассвет", "uz": "Tong"},
    "look_nude": {"ru": "Нюд", "uz": "Nyud"},
    "look_for_barbers": {"ru": "для барберов", "uz": "barberlar uchun"},
    "look_for_salons": {"ru": "для салонов красоты", "uz": "go‘zallik salonlari uchun"},
    # --- Кабинет ---------------------------------------------------------------------------
    "features_title": {
        "ru": "Кабинет мастера в\u00a0том\u00a0же Telegram",
        "uz": "Master kabineti shu\u00a0Telegramning o‘zida",
    },
    "features_lead": {
        "ru": "Отдельную программу ставить не нужно, всё открывается с телефона.",
        "uz": "Alohida dastur o‘rnatish shart emas, hammasi telefondan ochiladi.",
    },
    "cabinet_alt_barber": {"ru": "Кабинет барбера: записи на сегодня", "uz": "Barber kabineti: bugungi yozuvlar"},
    "cabinet_alt_salon": {
        "ru": "Кабинет стилиста: записи на сегодня с фото услуг",
        "uz": "Stilist kabineti: bugungi yozuvlar va xizmat rasmlari",
    },
    "f_booking_title": {"ru": "Запись круглосуточно", "uz": "Kecha-kunduz yozilish"},
    "f_booking_text": {
        "ru": "Клиенты записываются ночью и в выходные, пока вы работаете или отдыхаете.",
        "uz": "Mijozlar tunda va dam olish kunlari ham yoziladi — siz ishlayotganingizda yoki dam olayotganingizda.",
    },
    "f_calendar_title": {"ru": "Календарь и клиенты", "uz": "Kalendar va mijozlar"},
    "f_calendar_text": {
        "ru": "Записи по дням, история каждого клиента, запись по телефону в пару касаний.",
        "uz": "Kunlar bo‘yicha yozuvlar, har bir mijoz tarixi, telefon orqali yozish — bir necha bosishda.",
    },
    "f_money_title": {"ru": "Деньги без тетрадки", "uz": "Pul hisobi daftarsiz"},
    "f_money_text": {
        "ru": "Доход за день, неделю и месяц, расходы, наличные и карта, неявки.",
        "uz": "Kunlik, haftalik va oylik daromad, xarajatlar, naqd va karta, kelmaganlar.",
    },
    "f_promo_title": {"ru": "Скидки и рассылка", "uz": "Chegirma va xabarlar"},
    "f_promo_text": {
        "ru": "Промокоды для клиентов и сообщение всем сразу через бота.",
        "uz": "Mijozlar uchun promokodlar va bot orqali hammaga birdan xabar.",
    },
    "f_comeback_title": {"ru": "Приглашение вернуться", "uz": "Qaytishga taklif"},
    "f_comeback_text": {
        "ru": "Бот сам зовёт клиента, который давно не приходил.",
        "uz": "Bot anchadan beri kelmagan mijozni o‘zi chaqiradi.",
    },
    "f_reviews_title": {"ru": "Оценки и отзывы", "uz": "Baholar va fikrlar"},
    "f_reviews_text": {
        "ru": "Через час после визита бот просит оценить мастера. Рейтинг виден клиентам.",
        "uz": "Tashrifdan bir soat o‘tib bot masterni baholashni so‘raydi. Reyting mijozlarga ko‘rinadi.",
    },
    # --- Салоны с командой -----------------------------------------------------------------
    "team_title": {"ru": "Салон и\u00a0барбершоп с\u00a0командой", "uz": "Jamoasi bor salon va barbershop"},
    "team_text": {
        "ru": "Клиент выбирает мастера, а владелец видит записи и деньги по каждому.",
        "uz": "Mijoz masterni tanlaydi, egasi esa har biri bo‘yicha yozuvlar va pulni ko‘radi.",
    },
    "team_1": {"ru": "Одна ссылка на всех мастеров", "uz": "Barcha masterlar uchun bitta havola"},
    "team_2": {
        "ru": "Услуги, график и выходные каждого",
        "uz": "Har birining xizmatlari, jadvali va dam olish kunlari",
    },
    "team_3": {"ru": "Зарплата: процент или ставка", "uz": "Ish haqi: foiz yoki belgilangan summa"},
    "team_4": {"ru": "Доход и расходы всего салона", "uz": "Butun salonning daromadi va xarajatlari"},
    "team_alt_room": {"ru": "Зал барбершопа с рядом кресел", "uz": "Barbershop zali, bir qator kreslolar"},
    "team_alt_page": {
        "ru": "Страница салона, где клиент выбирает мастера",
        "uz": "Salon sahifasi, mijoz masterni tanlaydi",
    },
    # --- Тарифы ----------------------------------------------------------------------------
    "pricing_title": {"ru": "14 дней бесплатно, потом помесячно", "uz": "14 kun bepul, keyin oylik to‘lov"},
    "pricing_lead": {"ru": "Клиенты пользуются ботом бесплатно.", "uz": "Mijozlar botdan bepul foydalanadi."},
    "per_month": {"ru": "в месяц", "uz": "oyiga"},
    "price_on_request": {"ru": "Цена по запросу", "uz": "Narx so‘rov bo‘yicha"},
    "plan_TARIFF_1": {"ru": "Барбер", "uz": "Barber"},
    "plan_MASTER_1": {"ru": "Мастер", "uz": "Master"},
    "plan_SHOP_1": {"ru": "Барбершоп", "uz": "Barbershop"},
    "plan_SALON_1": {"ru": "Салон", "uz": "Salon"},
    "plan_solo_who": {"ru": "Вы работаете один", "uz": "Yolg‘iz ishlaysiz"},
    "plan_shop_who": {"ru": "У вас команда", "uz": "Jamoangiz bor"},
    "plan_includes_all": {
        "ru": "Запись, напоминания, карточка записи, кабинет, финансы, отзывы и ваша страница.",
        "uz": "Yozilish, eslatmalar, yozuv kartochkasi, kabinet, moliya, fikrlar va o‘z sahifangiz.",
    },
    "plan_shop_text": {
        "ru": "Всё, что есть у одного мастера, и кабинет владельца. Включено мастеров: {included}, каждый следующий {extra} в месяц.",
        "uz": "Bitta masterda bor hamma narsa va egasi uchun kabinet. {included} ta master kiritilgan, har bir keyingisi oyiga {extra}.",
    },
    "connect_TARIFF_1": {"ru": "Подключить барбера", "uz": "Barberni ulash"},
    "connect_MASTER_1": {"ru": "Подключить мастера", "uz": "Masterni ulash"},
    "connect_SHOP_1": {"ru": "Подключить барбершоп", "uz": "Barbershopni ulash"},
    "connect_SALON_1": {"ru": "Подключить салон", "uz": "Salonni ulash"},
    # --- Вопросы ---------------------------------------------------------------------------
    "faq_title": {"ru": "Частые вопросы", "uz": "Ko‘p beriladigan savollar"},
    "faq_1_q": {"ru": "Клиенту нужно что-то скачивать?", "uz": "Mijoz biror narsa yuklab olishi kerakmi?"},
    "faq_1_a": {
        "ru": "Нет. Всё работает внутри Telegram: клиент нажимает ссылку, делится номером телефона и записывается.",
        "uz": "Yo‘q. Hammasi Telegram ichida ishlaydi: mijoz havolani bosadi, telefon raqamini ulashadi va yoziladi.",
    },
    "faq_2_q": {"ru": "Как подключиться?", "uz": "Qanday ulanish mumkin?"},
    "faq_2_a": {
        "ru": "Напишите нам в Telegram. Мы пришлём приглашение, вы заполните услуги и график, и можно ставить ссылку.",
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
        "ru": "Напишите нам: подключим и поможем настроить услуги и график.",
        "uz": "Bizga yozing — ulaymiz va xizmatlar hamda ish jadvalini sozlashga yordam beramiz.",
    },
    "cta_button": {"ru": "Написать в Telegram", "uz": "Telegramda yozish"},
    # --- Страница мастера ----------------------------------------------------------------
    "min": {"ru": "мин", "uz": "daq"},
    "barber_meta_title": {"ru": "{name} — запись онлайн в Telegram", "uz": "{name} — Telegram orqali onlayn yozilish"},
    "barber_meta_description": {
        "ru": "Услуги, цены и свободное время мастера {name}. Запись за минуту в Telegram.",
        "uz": "{name}: xizmatlari, narxlari va bo‘sh vaqti. Telegramda bir daqiqada yozilish.",
    },
    "shop_meta_title": {
        "ru": "{name} — запись онлайн в Telegram",
        "uz": "{name} — Telegram orqali onlayn yozilish",
    },
    "shop_meta_description": {
        "ru": "{name}: мастера, цены и свободное время. Запись за минуту в Telegram.",
        "uz": "{name}: masterlar, narxlar va bo‘sh vaqt. Telegramda bir daqiqada yozilish.",
    },
    "shop_barbers": {"ru": "Мастера", "uz": "Masterlar"},
    "shop_no_barbers": {"ru": "Скоро здесь появятся мастера.", "uz": "Tez orada bu yerda masterlar paydo bo‘ladi."},
    "price_from": {"ru": "от {value}", "uz": "{value} dan"},
    "book_in_telegram": {"ru": "Записаться в Telegram", "uz": "Telegramda yozilish"},
    "copy_link": {"ru": "Скопировать ссылку", "uz": "Havolani nusxalash"},
    "copied": {"ru": "Ссылка скопирована", "uz": "Havola nusxalandi"},
    "services": {"ru": "Услуги", "uz": "Xizmatlar"},
    "no_services": {"ru": "Мастер ещё не добавил услуги.", "uz": "Master hali xizmatlarni qo‘shmagan."},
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
    "made_with": {"ru": "Онлайн-запись работает на SalonOS", "uz": "Onlayn yozilish SalonOS’da ishlaydi"},
    "not_found_title": {"ru": "Страница не найдена", "uz": "Sahifa topilmadi"},
    "not_found_text": {
        "ru": "Возможно, мастер сменил адрес страницы или временно не принимает записи.",
        "uz": "Ehtimol, master sahifa manzilini o‘zgartirgan yoki vaqtincha yozuv qabul qilmayapti.",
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
