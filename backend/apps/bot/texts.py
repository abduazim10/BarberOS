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
    # --- Уведомления о записях (раздел 6) -----------------------------------------
    "notify_new_appointment": {
        "ru": "Новая запись\n<b>{client}</b> · {service}\n{when}",
        "uz": "Yangi yozuv\n<b>{client}</b> · {service}\n{when}",
    },
    "btn_cancel_appointment": {"ru": "Отменить", "uz": "Bekor qilish"},
    "notify_confirmed": {
        "ru": "Вы записаны к мастеру <b>{barber}</b>\n{service}\n{when}{address}",
        "uz": "Siz <b>{barber}</b> ustasiga yozildingiz\n{service}\n{when}{address}",
    },
    "notify_rescheduled_by_client": {
        "ru": "<b>{client}</b> перенёс(ла) запись\n{service}\nБыло: {old}\nСтало: {when}",
        "uz": "<b>{client}</b> yozuvni ko‘chirdi\n{service}\nAvval: {old}\nEndi: {when}",
    },
    "notify_rescheduled_by_barber": {
        "ru": "Мастер <b>{barber}</b> перенёс вашу запись\n{service}\nБыло: {old}\nСтало: {when}{address}",
        "uz": "<b>{barber}</b> ustasi yozuvingizni ko‘chirdi\n{service}\nAvval: {old}\nEndi: {when}{address}",
    },
    "notify_cancelled_by_client": {
        "ru": "<b>{client}</b> отменил(а) запись\n{service}\n{when}",
        "uz": "<b>{client}</b> yozuvni bekor qildi\n{service}\n{when}",
    },
    "notify_cancelled_by_barber": {
        "ru": "Мастер <b>{barber}</b> отменил вашу запись\n{service}\n{when}\nПричина: {reason}",
        "uz": "<b>{barber}</b> ustasi yozuvingizni bekor qildi\n{service}\n{when}\nSabab: {reason}",
    },
    "reminder_24h": {
        "ru": "Напоминание: завтра в {time} — {service} у мастера <b>{barber}</b>{address}",
        "uz": "Eslatma: ertaga soat {time} da — {service}, usta <b>{barber}</b>{address}",
    },
    "reminder_2h": {
        "ru": "Через 2 часа, в {time} — {service} у мастера <b>{barber}</b>{address}",
        "uz": "2 soatdan keyin, soat {time} da — {service}, usta <b>{barber}</b>{address}",
    },
    # --- «Клиент пришёл?» и оплата (раздел 3.8) -------------------------------------
    "attendance_question": {
        "ru": "Клиент пришёл?\n<b>{client}</b> · {service}\n{when}",
        "uz": "Mijoz keldimi?\n<b>{client}</b> · {service}\n{when}",
    },
    "btn_yes": {"ru": "Да", "uz": "Ha"},
    "btn_no": {"ru": "Нет", "uz": "Yo‘q"},
    "ask_payment": {"ru": "Как клиент оплатил?", "uz": "Mijoz qanday to‘ladi?"},
    "btn_cash": {"ru": "Наличные", "uz": "Naqd"},
    "btn_card": {"ru": "Карта", "uz": "Karta"},
    "marked_completed_cash": {
        "ru": "Готово: визит завершён, оплата наличными.",
        "uz": "Tayyor: tashrif yakunlandi, naqd to‘lov.",
    },
    "marked_completed_card": {
        "ru": "Готово: визит завершён, оплата картой.",
        "uz": "Tayyor: tashrif yakunlandi, karta orqali to‘lov.",
    },
    "marked_no_show": {"ru": "Отмечено: клиент не пришёл.", "uz": "Belgilandi: mijoz kelmadi."},
    "already_marked": {"ru": "Эта запись уже отмечена.", "uz": "Bu yozuv allaqachon belgilangan."},
    "mark_too_early": {
        "ru": "Отметить приход можно после начала записи.",
        "uz": "Kelganini yozuv boshlangandan keyin belgilash mumkin.",
    },
    "appointment_not_found": {"ru": "Запись не найдена.", "uz": "Yozuv topilmadi."},
    # --- Отмена записи барбером из бота -------------------------------------------
    "ask_cancel_reason": {
        "ru": "Напишите причину отмены одним сообщением — её получит клиент.",
        "uz": "Bekor qilish sababini bitta xabarda yozing — uni mijoz oladi.",
    },
    "btn_keep_appointment": {"ru": "Не отменять", "uz": "Bekor qilmaslik"},
    "appointment_kept": {"ru": "Хорошо, запись остаётся.", "uz": "Yaxshi, yozuv qoladi."},
    "appointment_cancelled_by_you": {"ru": "Запись отменена.", "uz": "Yozuv bekor qilindi."},
    "client_will_be_notified": {
        "ru": "Клиент получит сообщение с причиной.",
        "uz": "Mijoz sabab bilan xabar oladi.",
    },
    "cannot_cancel": {"ru": "Эту запись уже нельзя отменить.", "uz": "Bu yozuvni endi bekor qilib bo‘lmaydi."},
    "reason_too_short": {
        "ru": "Напишите причину текстом — её получит клиент.",
        "uz": "Sababni matn bilan yozing — uni mijoz oladi.",
    },
    # --- Предоплата (раздел 3.5) -----------------------------------------------------
    "payment_details": {
        "ru": "Для записи к мастеру <b>{barber}</b> нужна предоплата <b>{amount}</b>.\n"
        "{service} · {when}\n\n"
        "Карта: {card}\nПолучатель: {holder}\n\n"
        "Оплатите до <b>{deadline}</b>, иначе бронь снимется. После перевода нажмите «Я оплатил» "
        "и пришлите сюда скриншот чека.",
        "uz": "<b>{barber}</b> ustasiga yozilish uchun <b>{amount}</b> oldindan to‘lov kerak.\n"
        "{service} · {when}\n\n"
        "Karta: {card}\nQabul qiluvchi: {holder}\n\n"
        "<b>{deadline}</b> gacha to‘lang, aks holda bron bekor bo‘ladi. O‘tkazmadan so‘ng «To‘ladim» "
        "tugmasini bosing va chek skrinshotini shu yerga yuboring.",
    },
    "btn_i_paid": {"ru": "Я оплатил", "uz": "To‘ladim"},
    "send_receipt": {
        "ru": "Пришлите сюда скриншот или файл чека одним сообщением.",
        "uz": "Chek skrinshotini yoki faylini shu yerga bitta xabarda yuboring.",
    },
    "receipt_accepted": {
        "ru": "Чек получен. Мастер проверит оплату — мы сообщим результат.",
        "uz": "Chek qabul qilindi. Usta to‘lovni tekshiradi — natijani xabar qilamiz.",
    },
    "receipt_for_barber": {
        "ru": "Клиент прислал чек предоплаты <b>{amount}</b>\n<b>{client}</b> · {service}\n{when}\n\n"
        "Проверьте поступление на карту.",
        "uz": "Mijoz <b>{amount}</b> oldindan to‘lov chekini yubordi\n<b>{client}</b> · {service}\n{when}\n\n"
        "Kartaga tushganini tekshiring.",
    },
    "btn_money_arrived": {"ru": "Деньги пришли", "uz": "Pul keldi"},
    "btn_money_missing": {"ru": "Не пришли", "uz": "Kelmadi"},
    "payment_review_reminder": {
        "ru": "Напоминание: клиент ждёт, подтвердите оплату.",
        "uz": "Eslatma: mijoz kutmoqda, to‘lovni tasdiqlang.",
    },
    "notify_prepayment_confirmed": {
        "ru": "Оплата подтверждена. Вы записаны к мастеру <b>{barber}</b>\n{service}\n{when}{address}",
        "uz": "To‘lov tasdiqlandi. Siz <b>{barber}</b> ustasiga yozildingiz\n{service}\n{when}{address}",
    },
    "notify_hold_expired": {
        "ru": "Время на оплату истекло, бронь снята: {service}, {when}. Можно записаться заново.",
        "uz": "To‘lov vaqti tugadi, bron bekor qilindi: {service}, {when}. Qaytadan yozilishingiz mumkin.",
    },
    "reason_payment_not_received": {"ru": "оплата не получена", "uz": "to‘lov kelmadi"},
    "notify_card_changed": {
        "ru": "Карта для предоплаты изменена: {card}. Если это были не вы — напишите администратору.",
        "uz": "Oldindan to‘lov kartasi o‘zgartirildi: {card}. Agar bu siz bo‘lmasangiz — administratorga yozing.",
    },
    "payment_confirmed_by_you": {
        "ru": "Оплата подтверждена, клиент записан.",
        "uz": "To‘lov tasdiqlandi, mijoz yozildi.",
    },
    "payment_rejected_by_you": {
        "ru": "Запись отменена: оплата не получена. Клиент получит сообщение.",
        "uz": "Yozuv bekor qilindi: to‘lov kelmadi. Mijoz xabar oladi.",
    },
    "payment_already_decided": {
        "ru": "По этой оплате решение уже принято.",
        "uz": "Bu to‘lov bo‘yicha qaror allaqachon qabul qilingan.",
    },
    "hold_expired_reply": {
        "ru": "Время на оплату истекло. Запишитесь заново.",
        "uz": "To‘lov vaqti tugadi. Qaytadan yoziling.",
    },
    "not_awaiting_payment": {
        "ru": "Эта запись не ждёт оплату.",
        "uz": "Bu yozuv to‘lovni kutmayapti.",
    },
    "receipt_already_sent": {
        "ru": "Чек уже отправлен — мастер проверяет оплату.",
        "uz": "Chek allaqachon yuborilgan — usta to‘lovni tekshirmoqda.",
    },
    # --- Подписка барбера (раздел 3.11) ---------------------------------------------
    "sub_activated": {
        "ru": "Ваш кабинет BarberOS активен до <b>{until}</b>.\nСсылка для клиентов:\n{link}",
        "uz": "BarberOS kabinetingiz <b>{until}</b> gacha faol.\nMijozlar uchun havola:\n{link}",
    },
    "sub_stopped": {
        "ru": "Подписка остановлена: клиенты не могут записаться, кабинет недоступен. Свяжитесь с администратором.",
        "uz": "Obuna to‘xtatildi: mijozlar yozila olmaydi, kabinet yopiq. Administrator bilan bog‘laning.",
    },
    "sub_ending_3d": {
        "ru": "Подписка BarberOS заканчивается <b>{until}</b> — через 3 дня. "
        "Чтобы продлить, свяжитесь с администратором.",
        "uz": "BarberOS obunasi <b>{until}</b> da tugaydi — 3 kundan keyin. "
        "Uzaytirish uchun administratorga murojaat qiling.",
    },
    "sub_ending_1d": {
        "ru": "Подписка BarberOS заканчивается завтра, <b>{until}</b>. Свяжитесь с администратором, чтобы продлить.",
        "uz": "BarberOS obunasi ertaga, <b>{until}</b> da tugaydi. Uzaytirish uchun administratorga murojaat qiling.",
    },
    # --- Админ (раздел 3.10) ---------------------------------------------------------------
    "admin_confirm_stop": {
        "ru": "Остановить барбера <b>{name}</b> (@{slug})?\n"
        "Клиенты не смогут записаться, кабинет и уведомления выключатся.",
        "uz": "<b>{name}</b> (@{slug}) ustasi to‘xtatilsinmi?\nMijozlar yozila olmaydi, kabinet va xabarlar o‘chadi.",
    },
    "admin_confirm_delete": {
        "ru": "Удалить все данные барбера <b>{name}</b> (@{slug})?\n"
        "Клиенты, записи, деньги и фото удалятся без возможности восстановления.",
        "uz": "<b>{name}</b> (@{slug}) ustasining barcha ma’lumotlari o‘chirilsinmi?\n"
        "Mijozlar, yozuvlar, pul va rasmlar qaytarib bo‘lmaydigan tarzda o‘chadi.",
    },
    "btn_confirm": {"ru": "Подтвердить", "uz": "Tasdiqlash"},
    "btn_cancel": {"ru": "Отмена", "uz": "Bekor qilish"},
    "admin_stopped_done": {"ru": "Барбер остановлен.", "uz": "Usta to‘xtatildi."},
    "admin_deleted_done": {"ru": "Данные барбера удалены.", "uz": "Usta ma’lumotlari o‘chirildi."},
    "admin_action_cancelled": {"ru": "Действие отменено.", "uz": "Amal bekor qilindi."},
    "admin_confirm_failed": {
        "ru": "Не получилось: подтверждение устарело или уже использовано. Повторите действие в панели.",
        "uz": "Bajarilmadi: tasdiq eskirgan yoki ishlatilgan. Amalni paneldan qaytaring.",
    },
    "summary_title": {"ru": "Сводка BarberOS на {date}", "uz": "BarberOS hisoboti, {date}"},
    "summary_ending": {"ru": "Заканчиваются в ближайшие 3 дня:", "uz": "Yaqin 3 kunda tugaydi:"},
    "summary_overdue": {
        "ru": "Срок истёк, но барбер не остановлен:",
        "uz": "Muddati o‘tgan, lekin usta to‘xtatilmagan:",
    },
    "summary_deletion": {"ru": "В очереди на удаление:", "uz": "O‘chirish navbatida:"},
    "use_buttons": {
        "ru": "Пользуйтесь кнопками под сообщениями или командой /start.",
        "uz": "Xabarlar ostidagi tugmalardan yoki /start buyrug‘idan foydalaning.",
    },
}

SUPPORTED_LANGUAGES = ("ru", "uz")
DEFAULT_LANGUAGE = "ru"


def t(key: str, lang: str, **values: str) -> str:
    """Текст по ключу на нужном языке; неизвестный язык — по-русски."""
    variants = TEXTS[key]
    text = variants.get(lang) or variants[DEFAULT_LANGUAGE]
    return text.format(**values) if values else text
