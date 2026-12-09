"""Тексты бота на русском и узбекском (латиница).

Тексты отправляются с parse_mode=HTML. Всё, что вводят люди (имена и т. п.),
перед подстановкой экранируется в flows.py через html.escape.

Узбекские тексты стоит вычитать носителю языка до запуска.
"""

from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    # --- Язык -------------------------------------------------------------------
    "choose_language": {
        "ru": "Assalomu alaykum! Здравствуйте!\nВыберите язык / Tilni tanlang",
        "uz": "Assalomu alaykum! Здравствуйте!\nВыберите язык / Tilni tanlang",
    },
    "language_saved": {"ru": "Язык: русский.", "uz": "Til: o‘zbekcha."},
    # --- Незнакомец (/start без ссылки) -----------------------------------------
    "info_block": {
        "ru": (
            "<b>BarberOS</b> — онлайн-запись к мастеру прямо в Telegram.\n\n"
            "• Клиенты записываются сами по вашей ссылке\n"
            "• Напоминания клиентам за 24 и 2 часа\n"
            "• Календарь, клиенты, доходы и статистика\n"
            "• Предоплата на вашу карту (тариф 2)\n\n"
            "Чтобы записаться к мастеру, откройте ссылку, которую он вам прислал."
        ),
        "uz": (
            "<b>BarberOS</b> — Telegram orqali ustaga onlayn yozilish.\n\n"
            "• Mijozlar sizning havolangiz orqali o‘zlari yoziladi\n"
            "• Mijozlarga 24 va 2 soat oldin eslatma\n"
            "• Kalendar, mijozlar, daromad va statistika\n"
            "• Kartangizga oldindan to‘lov (2-tarif)\n\n"
            "Ustaga yozilish uchun u yuborgan havolani oching."
        ),
    },
    "btn_i_am_master": {"ru": "Я мастер — хочу подключиться", "uz": "Men ustaman — ulanmoqchiman"},
    # --- Контакт -------------------------------------------------------------------
    "ask_contact_client": {
        "ru": "Вы записываетесь к мастеру <b>{name}</b>.\nЧтобы продолжить, поделитесь номером телефона кнопкой ниже.",
        "uz": "Siz <b>{name}</b> ustasiga yozilmoqdasiz.\n"
        "Davom etish uchun quyidagi tugma orqali telefon raqamingizni yuboring.",
    },
    "ask_contact_barber": {
        "ru": "Регистрация мастера в BarberOS.\nПоделитесь номером телефона кнопкой ниже.",
        "uz": "BarberOS’da usta sifatida ro‘yxatdan o‘tish.\nQuyidagi tugma orqali telefon raqamingizni yuboring.",
    },
    "btn_send_contact": {"ru": "Отправить мой контакт", "uz": "Kontaktimni yuborish"},
    "contact_saved": {"ru": "Спасибо, номер подтверждён.", "uz": "Rahmat, raqamingiz tasdiqlandi."},
    "contact_not_own": {
        "ru": "Это не ваш контакт. Нажмите кнопку «Отправить мой контакт» ниже.",
        "uz": "Bu sizning kontaktingiz emas. Quyidagi «Kontaktimni yuborish» tugmasini bosing.",
    },
    "contact_bad_phone": {
        "ru": "Не удалось распознать номер. Попробуйте ещё раз кнопкой ниже.",
        "uz": "Raqamni aniqlab bo‘lmadi. Quyidagi tugma orqali qayta urinib ko‘ring.",
    },
    "contact_not_needed": {
        "ru": "Номер сохранён. Чтобы записаться, откройте ссылку мастера.",
        "uz": "Raqam saqlandi. Yozilish uchun usta havolasini oching.",
    },
    # --- Клиент и ссылка барбера ------------------------------------------------
    "barber_card": {"ru": "<b>{name}</b>\nМастер в BarberOS", "uz": "<b>{name}</b>\nBarberOS ustasi"},
    "btn_book": {"ru": "Записаться", "uz": "Yozilish"},
    "booking_soon": {
        "ru": "Онлайн-запись через приложение откроется в ближайшее время.",
        "uz": "Ilova orqali onlayn yozilish tez orada ochiladi.",
    },
    "link_not_found": {
        "ru": "Ссылка не найдена. Попросите мастера прислать её ещё раз.",
        "uz": "Havola topilmadi. Ustadan uni qayta yuborishini so‘rang.",
    },
    "barber_not_open": {
        "ru": "Мастер ещё не открыл онлайн-запись. Попробуйте позже.",
        "uz": "Usta hali onlayn yozilishni ochmagan. Keyinroq urinib ko‘ring.",
    },
    "barber_unavailable": {
        "ru": "Запись к этому мастеру сейчас недоступна.",
        "uz": "Hozircha bu ustaga yozilib bo‘lmaydi.",
    },
    "client_blocked": {
        "ru": "Запись к этому мастеру недоступна. Свяжитесь с мастером.",
        "uz": "Bu ustaga yozilish mumkin emas. Usta bilan bog‘laning.",
    },
    "own_link": {
        "ru": "Это ваша ссылка для клиентов. Отправляйте её клиентам — по ней они будут записываться к вам.",
        "uz": "Bu mijozlar uchun sizning havolangiz. Uni mijozlarga yuboring — ular shu orqali sizga yoziladi.",
    },
    "choose_barber": {"ru": "К кому записаться в этот раз?", "uz": "Bu safar kimga yozilasiz?"},
    # --- Приглашение барбера -----------------------------------------------------
    "invite_ok": {
        "ru": "Кабинет мастера создан.\n"
        "Администратор активирует его после оплаты подписки. "
        "А пока можно настроить профиль, услуги и график.",
        "uz": "Usta kabineti yaratildi.\n"
        "Obuna to‘langanidan so‘ng administrator uni faollashtiradi. "
        "Hozircha profil, xizmatlar va ish jadvalini sozlashingiz mumkin.",
    },
    # --- Привязка клиента, заведённого барбером вручную (раздел 3.13) ----------------
    "ask_contact_client_link": {
        "ru": "Мастер пригласил вас подключиться к BarberOS — так вы будете видеть свои записи "
        "и получать напоминания.\nПоделитесь номером телефона кнопкой ниже.",
        "uz": "Usta sizni BarberOS’ga ulanishga taklif qildi — shunda yozuvlaringizni ko‘rasiz "
        "va eslatmalar olasiz.\nQuyidagi tugma orqali telefon raqamingizni yuboring.",
    },
    "client_linked": {
        "ru": "Готово! Вы подключены к мастеру <b>{name}</b>. Напоминания о записях будут приходить сюда.",
        "uz": "Tayyor! Siz <b>{name}</b> ustasiga ulandingiz. Yozuvlar haqidagi eslatmalar shu yerga keladi.",
    },
    "client_link_mismatch": {
        "ru": "Эта ссылка предназначена другому номеру телефона. Обратитесь к мастеру.",
        "uz": "Bu havola boshqa telefon raqami uchun. Usta bilan bog‘laning.",
    },
    "client_link_invalid": {
        "ru": "Ссылка недействительна или уже использована. Попросите мастера прислать новую.",
        "uz": "Havola yaroqsiz yoki allaqachon ishlatilgan. Ustadan yangisini so‘rang.",
    },
    "client_link_own": {
        "ru": "Это ссылка для вашего клиента — отправьте её ему.",
        "uz": "Bu mijozingiz uchun havola — uni mijozga yuboring.",
    },
    "barber_client_linked": {
        "ru": "Клиент <b>{name}</b> подключился к боту. Теперь он будет получать напоминания.",
        "uz": "<b>{name}</b> mijozi botga ulandi. Endi u eslatmalar oladi.",
    },
    "barber_client_link_mismatch": {
        "ru": "Кто-то с другим номером пытался открыть ссылку клиента <b>{name}</b>. Привязка не выполнена.",
        "uz": "Boshqa raqamli kimdir <b>{name}</b> mijozining havolasini ochmoqchi bo‘ldi. Ulanish amalga oshmadi.",
    },
    "barber_client_link_blocked": {
        "ru": "Ссылка клиента <b>{name}</b> заблокирована: 5 попыток с чужим номером. "
        "Если нужно, выпустите новую в кабинете.",
        "uz": "<b>{name}</b> mijozining havolasi bloklandi: begona raqamdan 5 ta urinish. "
        "Kerak bo‘lsa, kabinetda yangisini yarating.",
    },
    "invite_not_found": {
        "ru": "Приглашение не найдено. Попросите администратора прислать новую ссылку.",
        "uz": "Taklif topilmadi. Administratordan yangi havola so‘rang.",
    },
    "invite_expired": {
        "ru": "Срок действия приглашения истёк. Попросите администратора прислать новую ссылку.",
        "uz": "Taklif muddati tugagan. Administratordan yangi havola so‘rang.",
    },
    "invite_used": {
        "ru": "Это приглашение уже использовано.",
        "uz": "Bu taklifdan allaqachon foydalanilgan.",
    },
    "invite_already_barber": {
        "ru": "У вас уже есть кабинет мастера.",
        "uz": "Sizda allaqachon usta kabineti bor.",
    },
    # --- Домашние экраны -----------------------------------------------------------
    "barber_home_pending": {
        "ru": "Ваш кабинет мастера ожидает активации администратором.",
        "uz": "Usta kabinetingiz administrator tomonidan faollashtirilishini kutmoqda.",
    },
    "barber_home_active": {
        "ru": "Ваш кабинет мастера.\nСсылка для клиентов:\n{link}",
        "uz": "Usta kabinetingiz.\nMijozlar uchun havola:\n{link}",
    },
    "barber_home_stopped": {
        "ru": "Подписка остановлена. Свяжитесь с администратором.",
        "uz": "Obuna to‘xtatilgan. Administrator bilan bog‘laning.",
    },
    "btn_cabinet": {"ru": "Мой кабинет", "uz": "Mening kabinetim"},
    "cabinet_soon": {
        "ru": "Кабинет в приложении откроется в ближайшее время.",
        "uz": "Ilovadagi kabinet tez orada ochiladi.",
    },
    "admin_home": {"ru": "Вы администратор BarberOS.", "uz": "Siz BarberOS administratorisiz."},
    "btn_admin": {"ru": "Админ-панель", "uz": "Admin panel"},
}

SUPPORTED_LANGUAGES = ("ru", "uz")
DEFAULT_LANGUAGE = "ru"


def t(key: str, lang: str, **values: str) -> str:
    """Текст по ключу на нужном языке; неизвестный язык — по-русски."""
    variants = TEXTS[key]
    text = variants.get(lang) or variants[DEFAULT_LANGUAGE]
    return text.format(**values) if values else text
