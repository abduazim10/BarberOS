/**
 * Тексты Mini App на русском и узбекском (латиница). Узбекские тексты стоит вычитать носителю языка.
 * Использование: t("book", lang) или t("price_value", lang, { value: "120 000" }).
 */

import { inThemeWords } from "./theme";
import type { Language } from "./types";

const TEXTS = {
  // Общее
  loading: { ru: "Загрузка…", uz: "Yuklanmoqda…" },
  retry: { ru: "Повторить", uz: "Qayta urinish" },
  close: { ru: "Закрыть", uz: "Yopish" },
  error_generic: { ru: "Что-то пошло не так. Попробуйте ещё раз.", uz: "Nimadir xato ketdi. Qayta urinib ko‘ring." },
  open_from_telegram: {
    ru: "Откройте приложение из Telegram — через бота BarberOS.",
    uz: "Ilovani Telegram orqali — BarberOS boti orqali oching.",
  },
  phone_required_title: { ru: "Нужен номер телефона", uz: "Telefon raqami kerak" },
  phone_required_text: {
    ru: "Вернитесь в чат с ботом и нажмите «Отправить мой контакт». Затем откройте приложение снова.",
    uz: "Bot bilan chatga qayting va «Kontaktimni yuborish» tugmasini bosing. So‘ng ilovani qayta oching.",
  },
  barber_not_found: {
    ru: "Мастер не найден или запись к нему сейчас недоступна.",
    uz: "Barber topilmadi yoki hozir unga yozilib bo‘lmaydi.",
  },

  // Барбершоп (3.16)
  shop_not_found: {
    ru: "Барбершоп не найден или запись сейчас недоступна.",
    uz: "Barbershop topilmadi yoki hozir yozilib bo‘lmaydi.",
  },
  choose_barber: { ru: "Выберите мастера", uz: "Barberni tanlang" },
  price_from: { ru: "от {value}", uz: "{value} dan" },
  no_barbers: { ru: "Пока не у кого записаться.", uz: "Hozircha yozilish uchun barber yo‘q." },
  barber_busy: { ru: "Свободного времени почти нет", uz: "Bo‘sh vaqt deyarli yo‘q" },

  // Карточка барбера
  my_appointments: { ru: "Мои записи", uz: "Yozuvlarim" }, // коротко: кнопка в шапке на узком экране
  open_map: { ru: "Открыть на карте", uz: "Xaritada ochish" },
  ratings_count: { ru: "оценок: {n}", uz: "{n} ta baho" },
  nearest_free_day: { ru: "Ближайший свободный день — {day}", uz: "Eng yaqin bo‘sh kun — {day}" },
  book: { ru: "Записаться", uz: "Yozilish" },
  rules_hint: {
    ru: "Перенести запись можно один раз, не позднее чем за 12 часов; отменить — не позднее чем за 24 часа.",
    uz: "Yozuvni bir marta, kamida 12 soat oldin ko‘chirish mumkin; bekor qilish — kamida 24 soat oldin.",
  },
  no_services: { ru: "Мастер ещё не добавил услуги.", uz: "Barber hali xizmatlarni qo‘shmagan." },

  // Услуги и время
  choose_service: { ru: "Выберите услугу", uz: "Xizmatni tanlang" },
  prepayment_badge: { ru: "Предоплата {value}", uz: "Oldindan to‘lov {value}" },
  date_and_time: { ru: "Дата и время", uz: "Sana va vaqt" },
  reschedule_title: { ru: "Перенос записи", uz: "Yozuvni ko‘chirish" },
  no_free_time: { ru: "В этот день свободного времени нет", uz: "Bu kunda bo‘sh vaqt yo‘q" },
  choose_time: { ru: "Выберите время", uz: "Vaqtni tanlang" },
  next: { ru: "Далее", uz: "Davom etish" },
  morning: { ru: "Утро", uz: "Ertalab" },
  afternoon: { ru: "День", uz: "Kunduzi" },
  evening: { ru: "Вечер", uz: "Kechqurun" },
  previous_month: { ru: "Предыдущий месяц", uz: "Oldingi oy" },
  next_month: { ru: "Следующий месяц", uz: "Keyingi oy" },
  all_services: { ru: "Все", uz: "Hammasi" },
  service_sections: { ru: "Разделы услуг", uz: "Xizmat bo‘limlari" },
  pay_on_site: { ru: "Оплата на месте", uz: "To‘lov joyida" },
  field_address: { ru: "Адрес", uz: "Manzil" },
  today: { ru: "Сегодня", uz: "Bugun" },

  // Предоплата
  prepayment: { ru: "Предоплата", uz: "Oldindan to‘lov" },
  prepayment_hint: {
    ru: "Мастер берёт предоплату переводом на карту. После записи у вас будет ограниченное время, чтобы её перевести.",
    uz: "Barber kartaga o‘tkazma orqali oldindan to‘lov oladi. Yozilgandan keyin uni o‘tkazish uchun cheklangan vaqt bo‘ladi.",
  },
  pay_title: { ru: "Оплатите предоплату", uz: "Oldindan to‘lovni to‘lang" },
  pay_amount: { ru: "Сумма", uz: "Summa" },
  pay_card: { ru: "Карта", uz: "Karta" },
  pay_holder: { ru: "Получатель", uz: "Qabul qiluvchi" },
  pay_until: { ru: "Оплатите до {time}, иначе бронь снимется.", uz: "{time} gacha to‘lang, aks holda bron bekor bo‘ladi." },
  copy_card: { ru: "Скопировать номер карты", uz: "Karta raqamini nusxalash" },
  card_copied: { ru: "Номер скопирован", uz: "Raqam nusxalandi" },
  i_paid: { ru: "Я оплатил", uz: "To‘ladim" },
  send_receipt_in_chat: {
    ru: "Пришлите скриншот или файл чека в чат с ботом — бот уже ждёт его. Мастер проверит оплату и подтвердит запись.",
    uz: "Chek skrinshotini yoki faylini bot bilan chatga yuboring — bot uni kutmoqda. Barber to‘lovni tekshirib, yozuvni tasdiqlaydi.",
  },
  go_to_chat: { ru: "Перейти в чат", uz: "Chatga o‘tish" },
  pay_now: { ru: "Оплатить", uz: "To‘lash" },
  review_hint: { ru: "Чек получен, мастер проверяет оплату.", uz: "Chek qabul qilindi, barber to‘lovni tekshirmoqda." },
  awaiting_hint: { ru: "Ждёт предоплату до {time}.", uz: "{time} gacha oldindan to‘lov kutilmoqda." },
  booked_pay: { ru: "Осталось оплатить", uz: "To‘lash qoldi" },

  // Подтверждение
  check_booking: { ru: "Проверьте запись", uz: "Yozuvni tekshiring" },
  field_master: { ru: "Мастер", uz: "Barber" },
  field_service: { ru: "Услуга", uz: "Xizmat" },
  field_date: { ru: "Дата", uz: "Sana" },
  field_time: { ru: "Время", uz: "Vaqt" },
  field_price: { ru: "Стоимость", uz: "Narxi" },
  promo_code: { ru: "Промокод, если есть", uz: "Promokod, agar bo‘lsa" },
  sale_today: { ru: "Сегодня {price}", uz: "Bugun {price}" },
  price_with_discount: { ru: "{price} · скидка {discount}", uz: "{price} · chegirma {discount}" },
  discount_hint: {
    ru: "Скидки мастера учитываются при записи — итоговая цена будет на следующем экране.",
    uz: "Barber chegirmalari yozilishda hisoblanadi — yakuniy narx keyingi ekranda.",
  },
  error_promo_invalid: { ru: "Промокод не найден или сейчас не действует", uz: "Promokod topilmadi yoki hozir amal qilmaydi" },
  error_promo_used: { ru: "Этот промокод вы уже использовали", uz: "Bu promokoddan allaqachon foydalangansiz" },
  phone_confirmed: { ru: "Номер подтверждён Telegram", uz: "Raqam Telegram orqali tasdiqlangan" },
  confirm_reschedule: { ru: "Перенести запись", uz: "Yozuvni ko‘chirish" },

  // Готово
  booked: { ru: "Вы записаны", uz: "Siz yozildingiz" },
  rescheduled: { ru: "Запись перенесена", uz: "Yozuv ko‘chirildi" },
  to_home: { ru: "На главную", uz: "Bosh sahifa" },

  // Мои записи
  tab_upcoming: { ru: "Предстоящие", uz: "Kelgusi" },
  tab_history: { ru: "История", uz: "Tarix" },
  empty_upcoming: { ru: "Предстоящих записей нет", uz: "Kelgusi yozuvlar yo‘q" },
  empty_history: { ru: "Прошедших записей пока нет", uz: "O‘tgan yozuvlar hozircha yo‘q" },
  reschedule: { ru: "Перенести", uz: "Ko‘chirish" },
  cancel: { ru: "Отменить", uz: "Bekor qilish" },
  too_late_to_change: {
    ru: "До визита меньше 12 часов — изменить запись нельзя. Свяжитесь с мастером.",
    uz: "Tashrifgacha 12 soatdan kam qoldi — yozuvni o‘zgartirib bo‘lmaydi. Barber bilan bog‘laning.",
  },
  too_late_to_cancel: {
    ru: "Отменить можно не позднее чем за 24 часа. Свяжитесь с мастером.",
    uz: "Kamida 24 soat oldin bekor qilish mumkin. Barber bilan bog‘laning.",
  },
  already_rescheduled: {
    ru: "Запись уже переносилась. Чтобы перенести ещё раз, свяжитесь с мастером.",
    uz: "Yozuv allaqachon ko‘chirilgan. Yana ko‘chirish uchun barber bilan bog‘laning.",
  },
  cancel_question: { ru: "Отменить запись?", uz: "Yozuv bekor qilinsinmi?" },
  cancel_effect: { ru: "Время освободится для других клиентов.", uz: "Vaqt boshqa mijozlar uchun bo‘shaydi." },
  yes_cancel: { ru: "Да, отменить", uz: "Ha, bekor qilish" },
  keep: { ru: "Оставить", uz: "Qoldirish" },
  cancel_reason: { ru: "Причина: «{reason}»", uz: "Sabab: «{reason}»" },

  // Статусы
  status_confirmed: { ru: "Подтверждена", uz: "Tasdiqlangan" },
  status_completed: { ru: "Завершена", uz: "Yakunlangan" },
  status_no_show: { ru: "Неявка", uz: "Kelmadi" },
  status_cancelled: { ru: "Отменена", uz: "Bekor qilingan" },
  status_cancelled_by_barber: { ru: "Отменена мастером", uz: "Barber bekor qilgan" },
  status_cancelled_by_client: { ru: "Отменена вами", uz: "Siz bekor qilgansiz" },
  status_awaiting_payment: { ru: "Ожидает оплаты", uz: "To‘lov kutilmoqda" },
  status_payment_review: { ru: "Проверка оплаты", uz: "To‘lov tekshirilmoqda" },
  status_expired: { ru: "Истекла", uz: "Muddati o‘tgan" },

  // Ошибки, которые сервер возвращает по-русски — для узбекского берём свой текст
  error_slot_unavailable: {
    ru: "Это время уже занято. Выберите другое.",
    uz: "Bu vaqt band. Boshqa vaqtni tanlang.",
  },
  error_client_blocked: {
    ru: "Запись к этому мастеру недоступна. Свяжитесь с мастером.",
    uz: "Bu barberga yozilish mumkin emas. Barber bilan bog‘laning.",
  },
  error_network: { ru: "Нет соединения с сервером.", uz: "Server bilan aloqa yo‘q." },
  error_hold_expired: {
    ru: "Время на оплату истекло, бронь снята. Запишитесь заново.",
    uz: "To‘lov vaqti tugadi, bron bekor qilindi. Qaytadan yoziling.",
  },

  // Единицы
  currency: { ru: "сум", uz: "so‘m" },
  minutes: { ru: "{m} мин", uz: "{m} daq" },
  hours: { ru: "{h} ч", uz: "{h} soat" },
} satisfies Record<string, Record<Language, string>>;

export type TextKey = keyof typeof TEXTS;

export function t(key: TextKey, lang: Language, values: Record<string, string> = {}): string {
  const template = TEXTS[key][lang] ?? TEXTS[key].ru;
  return inThemeWords(template).replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? "");
}

/** Текст ошибки на языке пользователя: известные коды переводим, иначе — сообщение сервера. */
export function errorText(code: string, serverMessage: string, lang: Language): string {
  const known: Record<string, TextKey> = {
    slot_unavailable: "error_slot_unavailable",
    client_blocked: "error_client_blocked",
    reschedule_too_late: "too_late_to_change",
    reschedule_limit: "already_rescheduled",
    cancel_too_late: "too_late_to_cancel",
    network: "error_network",
    hold_expired: "error_hold_expired",
    receipt_already_sent: "review_hint",
    promo_invalid: "error_promo_invalid",
    promo_used: "error_promo_used",
  };
  const key = known[code];
  if (key) return t(key, lang);
  return lang === "ru" && serverMessage ? serverMessage : t("error_generic", lang);
}

export const WEEKDAYS_SHORT: Record<Language, string[]> = {
  // Порядок как у Date.getUTCDay(): воскресенье — 0.
  ru: ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"],
  uz: ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"],
};

export const WEEKDAYS_FULL: Record<Language, string[]> = {
  ru: ["Воскресенье", "Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"],
  uz: ["Yakshanba", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"],
};

export const MONTHS_GENITIVE: Record<Language, string[]> = {
  ru: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
  uz: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
};

export const MONTHS_NOMINATIVE: Record<Language, string[]> = {
  ru: ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
  uz: ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"],
};
