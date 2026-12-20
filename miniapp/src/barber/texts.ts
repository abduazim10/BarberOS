/**
 * Тексты кабинета барбера на русском и узбекском (латиница).
 * Отдельно от клиентских (../i18n.ts), чтобы оба файла оставались обозримыми.
 * Узбекские тексты стоит вычитать носителю языка.
 */

import type { Language } from "../types";

const TEXTS = {
  // Меню
  tab_calendar: { ru: "Календарь", uz: "Kalendar" },
  tab_clients: { ru: "Клиенты", uz: "Mijozlar" },
  tab_services: { ru: "Услуги", uz: "Xizmatlar" },
  tab_finance: { ru: "Финансы", uz: "Moliya" },
  tab_more: { ru: "Ещё", uz: "Yana" },
  pending_notice: {
    ru: "Кабинет ждёт активации администратором. Клиенты пока не могут записаться, но всё можно настроить.",
    uz: "Kabinet administrator tomonidan faollashtirilishini kutmoqda. Mijozlar hozircha yozila olmaydi, lekin hammasini sozlash mumkin.",
  },
  stopped_notice: {
    ru: "Подписка остановлена. Свяжитесь с администратором.",
    uz: "Obuna to‘xtatilgan. Administrator bilan bog‘laning.",
  },
  save: { ru: "Сохранить", uz: "Saqlash" },

  // Барбершоп (3.16)
  shop: { ru: "Барбершоп", uz: "Barbershop" },
  shop_tab_summary: { ru: "Сводка", uz: "Hisobot" },
  shop_tab_barbers: { ru: "Мастера", uz: "Barberlar" },
  shop_tab_clients: { ru: "Клиенты", uz: "Mijozlar" },
  shop_tab_settings: { ru: "Настройки", uz: "Sozlamalar" },
  shop_name: { ru: "Название барбершопа", uz: "Barbershop nomi" },
  shop_about: { ru: "О барбершопе", uz: "Barbershop haqida" },
  shop_slug_hint: { ru: "После смены адреса старая ссылка перестанет работать.", uz: "Manzil o‘zgarsa, eski havola ishlamay qoladi." },
  shop_link: { ru: "Ссылка барбершопа", uz: "Barbershop havolasi" },
  shop_barbers_count: { ru: "Мастеров: {n} из {max}", uz: "Barberlar: {n} / {max}" },
  shop_invite: { ru: "Пригласить мастера", uz: "Barber taklif qilish" },
  shop_invite_hint: {
    ru: "Ссылка одноразовая. Мастер откроет её в Telegram и получит свой кабинет в барбершопе.",
    uz: "Havola bir martalik. Barber uni Telegramda ochib, barbershopda o‘z kabinetini oladi.",
  },
  shop_full: { ru: "Все места заняты. Чтобы добавить мастера, напишите администратору.", uz: "Barcha joylar band. Barber qo‘shish uchun administratorga yozing." },
  shop_remove: { ru: "Убрать", uz: "Chiqarish" },
  shop_remove_confirm: {
    ru: "Убрать {name} из барбершопа? Доступ к кабинету закроется, а клиенты и история останутся у барбершопа.",
    uz: "{name} barbershopdan chiqarilsinmi? Kabinetga kirish yopiladi, mijozlar va tarix barbershopda qoladi.",
  },
  shop_owner_badge: { ru: "Владелец", uz: "Egasi" },
  shop_income: { ru: "Доход барбершопа", uz: "Barbershop daromadi" },
  shop_barber_expenses: { ru: "Расходы мастеров", uz: "Barberlar xarajatlari" },
  shop_expenses: { ru: "Расходы барбершопа", uz: "Barbershop xarajatlari" },
  shop_leaders: { ru: "Лидеры", uz: "Yetakchilar" },
  leader_clients: { ru: "Больше всех клиентов", uz: "Eng ko‘p mijoz" },
  leader_income: { ru: "Больше всех заработал", uz: "Eng ko‘p daromad" },
  leader_cancelled: { ru: "Больше всех отмен", uz: "Eng ko‘p bekor qilish" },
  shop_by_barber: { ru: "По мастерам", uz: "Barberlar bo‘yicha" },
  shop_barber_line: {
    ru: "Клиентов {clients} · обслужено {completed} · отмен {cancelled} · не пришли {no_show}",
    uz: "Mijozlar {clients} · xizmat {completed} · bekor {cancelled} · kelmadi {no_show}",
  },
  shop_left_badge: { ru: "ушёл", uz: "ketgan" },
  shop_manage: { ru: "Услуги, график и записи", uz: "Xizmatlar, jadval va yozilishlar" },
  acting_banner: {
    ru: "Кабинет мастера {name}. Мастер получит уведомление о ваших изменениях.",
    uz: "{name} kabineti. Barber o‘zgarishlaringiz haqida xabar oladi.",
  },
  acting_exit: { ru: "Назад к барбершопу", uz: "Barbershopga qaytish" },
  link_stats: { ru: "Ваша ссылка", uz: "Havolangiz" },
  shop_link_stats: { ru: "Ссылка барбершопа", uz: "Barbershop havolasi" },
  link_opened: { ru: "Открыли", uz: "Ochdi" },
  link_registered: { ru: "Оставили номер", uz: "Raqam qoldirdi" },
  link_booked: { ru: "Записались сами", uz: "O‘zi yozildi" },
  link_stats_hint: {
    ru: "Каждый человек считается один раз в день. «Записались сами» — записи клиентов через бота, без ваших.",
    uz: "Har bir odam kuniga bir marta hisoblanadi. «O‘zi yozildi» — mijozlarning bot orqali yozilishlari, siznikisiz.",
  },
  shop_barber_link: { ru: "Ссылка: открыли {opened} · записались {booked}", uz: "Havola: ochdi {opened} · yozildi {booked}" },
  new_shop_expense: { ru: "Расход барбершопа", uz: "Barbershop xarajati" },
  add_shop_expense: { ru: "Расход барбершопа", uz: "Barbershop xarajati" },
  no_shop_expenses: { ru: "Расходов барбершопа за период нет", uz: "Bu davrda barbershop xarajatlari yo‘q" },
  shop_clients_hint: {
    ru: "Все клиенты барбершопа. Свою базу вы видите во вкладке «Клиенты».",
    uz: "Barbershopning barcha mijozlari. O‘z bazangiz «Mijozlar» bo‘limida.",
  },
  shop_cancelled: { ru: "Отмены", uz: "Bekor qilingan" },
  notify_summary: { ru: "Ежедневная сводка по барбершопу", uz: "Barbershop bo‘yicha kunlik hisobot" },
  notify_other_bookings: { ru: "Уведомления о записях к другим мастерам", uz: "Boshqa barberlarga yozuvlar haqida xabarlar" },
  export_excel: { ru: "Скачать Excel", uz: "Excel yuklab olish" },
  export_sent_to_bot: { ru: "Файл отправлен в чат с ботом", uz: "Fayl bot chatiga yuborildi" },
  saved: { ru: "Сохранено", uz: "Saqlandi" },
  delete: { ru: "Удалить", uz: "O‘chirish" },
  cancel_action: { ru: "Отмена", uz: "Bekor" },
  back_to_list: { ru: "Готово", uz: "Tayyor" },

  // Календарь
  view_day: { ru: "День", uz: "Kun" },
  view_week: { ru: "Неделя", uz: "Hafta" },
  view_month: { ru: "Месяц", uz: "Oy" },
  today: { ru: "Сегодня", uz: "Bugun" },
  new_appointment: { ru: "Записать клиента", uz: "Mijozni yozish" },
  no_appointments_day: { ru: "Записей нет", uz: "Yozuvlar yo‘q" },
  unmarked: { ru: "Не отмечено", uz: "Belgilanmagan" },
  status_cancelled_by_client: { ru: "Отменил клиент", uz: "Mijoz bekor qildi" },
  status_cancelled_by_you: { ru: "Отменена вами", uz: "Siz bekor qildingiz" },

  // Запись
  appointment: { ru: "Запись", uz: "Yozuv" },
  field_client: { ru: "Клиент", uz: "Mijoz" },
  field_phone: { ru: "Телефон", uz: "Telefon" },
  field_service: { ru: "Услуга", uz: "Xizmat" },
  field_when: { ru: "Когда", uz: "Qachon" },
  field_price: { ru: "Стоимость", uz: "Narxi" },
  field_payment: { ru: "Оплата", uz: "To‘lov" },
  field_source: { ru: "Кто записал", uz: "Kim yozdi" },
  source_client: { ru: "Клиент сам", uz: "Mijozning o‘zi" },
  source_barber: { ru: "Вы", uz: "Siz" },
  cash: { ru: "Наличные", uz: "Naqd" },
  card: { ru: "Карта", uz: "Karta" },
  came: { ru: "Пришёл", uz: "Keldi" },
  no_show: { ru: "Не пришёл", uz: "Kelmadi" },
  how_paid: { ru: "Как клиент оплатил?", uz: "Mijoz qanday to‘ladi?" },
  reschedule: { ru: "Перенести", uz: "Ko‘chirish" },
  cancel_appointment: { ru: "Отменить запись", uz: "Yozuvni bekor qilish" },
  cancel_reason: { ru: "Причина — её получит клиент", uz: "Sabab — uni mijoz oladi" },
  cancel_with_reason: { ru: "Отменить с этой причиной", uz: "Shu sabab bilan bekor qilish" },
  no_telegram_hint: {
    ru: "Клиент без Telegram — уведомление ему не придёт.",
    uz: "Mijozda Telegram yo‘q — unga xabar bormaydi.",
  },
  call_client: { ru: "Позвонить", uz: "Qo‘ng‘iroq qilish" },

  // Ручная запись
  pick_client: { ru: "Кого записать?", uz: "Kimni yozamiz?" },
  search_client: { ru: "Имя или телефон", uz: "Ism yoki telefon" },
  new_client: { ru: "Новый клиент", uz: "Yangi mijoz" },
  client_name: { ru: "Имя", uz: "Ism" },
  phone_optional: { ru: "Телефон (необязательно)", uz: "Telefon (ixtiyoriy)" },
  add_client: { ru: "Добавить клиента", uz: "Mijoz qo‘shish" },
  pick_service: { ru: "Услуга", uz: "Xizmat" },
  pick_time: { ru: "Дата и время", uz: "Sana va vaqt" },
  free_time: { ru: "Свободное время по графику", uz: "Jadval bo‘yicha bo‘sh vaqt" },
  other_time: { ru: "Или укажите время вручную", uz: "Yoki vaqtni qo‘lda kiriting" },
  any_time_hint: {
    ru: "Вы можете записать и вне графика, но не на выходной и не поверх другой записи.",
    uz: "Jadvaldan tashqari ham yozish mumkin, lekin dam olish kuniga va boshqa yozuv ustiga emas.",
  },
  book_client: { ru: "Записать", uz: "Yozish" },
  move_here: { ru: "Перенести сюда", uz: "Shu yerga ko‘chirish" },
  no_free_time: { ru: "По графику свободного времени нет", uz: "Jadval bo‘yicha bo‘sh vaqt yo‘q" },

  // Клиенты
  no_clients: {
    ru: "Клиентов пока нет. Они появятся, когда запишутся по вашей ссылке.",
    uz: "Hozircha mijozlar yo‘q. Ular havolangiz orqali yozilganda paydo bo‘ladi.",
  },
  badge_blocked: { ru: "Заблокирован", uz: "Bloklangan" },
  badge_telegram: { ru: "Telegram", uz: "Telegram" },
  badge_no_telegram: { ru: "Без Telegram", uz: "Telegramsiz" },
  visits: { ru: "Визиты", uz: "Tashriflar" },
  no_shows: { ru: "Неявки", uz: "Kelmaganlar" },
  total_spent: { ru: "Сумма", uz: "Jami" },
  notes: { ru: "Заметки (видите только вы)", uz: "Eslatmalar (faqat siz ko‘rasiz)" },
  history: { ru: "История записей", uz: "Yozuvlar tarixi" },
  no_history: { ru: "Записей ещё не было", uz: "Hali yozuvlar bo‘lmagan" },
  block: { ru: "Заблокировать", uz: "Bloklash" },
  unblock: { ru: "Разблокировать", uz: "Blokdan chiqarish" },
  block_hint: {
    ru: "Заблокированный клиент не сможет сам записаться к вам.",
    uz: "Bloklangan mijoz sizga o‘zi yozila olmaydi.",
  },
  link_title: { ru: "Подключить к боту", uz: "Botga ulash" },
  link_hint: {
    ru: "Отправьте клиенту ссылку. Он откроет её в Telegram и подтвердит номер — привязка только при совпадении номера.",
    uz: "Mijozga havolani yuboring. U Telegramda ochib, raqamini tasdiqlaydi — ulanish faqat raqam mos kelsa.",
  },
  get_link: { ru: "Получить ссылку", uz: "Havolani olish" },
  share: { ru: "Поделиться", uz: "Ulashish" },
  copy: { ru: "Скопировать", uz: "Nusxalash" },
  copied: { ru: "Скопировано", uz: "Nusxalandi" },
  unlink: { ru: "Отвязать Telegram", uz: "Telegramni uzish" },

  // Услуги
  add_service: { ru: "Добавить услугу", uz: "Xizmat qo‘shish" },
  service: { ru: "Услуга", uz: "Xizmat" },
  service_name: { ru: "Название", uz: "Nomi" },
  description: { ru: "Описание", uz: "Tavsif" },
  price_sum: { ru: "Цена, сум", uz: "Narxi, so‘m" },
  duration_min: { ru: "Длительность, мин", uz: "Davomiyligi, daq" },
  buffer_before: { ru: "Перерыв до, мин", uz: "Oldin tanaffus, daq" },
  buffer_after: { ru: "Перерыв после, мин", uz: "Keyin tanaffus, daq" },
  buffer_hint: {
    ru: "Перерывы — время на подготовку и уборку. Клиент их не видит, но они занимают ваше время.",
    uz: "Tanaffuslar — tayyorgarlik va tozalash vaqti. Mijoz ularni ko‘rmaydi, lekin ular vaqtingizni egallaydi.",
  },
  service_active: { ru: "Доступна для записи", uz: "Yozilish uchun ochiq" },
  archive_service: { ru: "Удалить услугу", uz: "Xizmatni o‘chirish" },
  archive_confirm: {
    ru: "Удалить услугу? Уже созданные записи сохранятся.",
    uz: "Xizmat o‘chirilsinmi? Mavjud yozuvlar saqlanadi.",
  },
  no_services: {
    ru: "Добавьте первую услугу — без неё клиенты не смогут записаться.",
    uz: "Birinchi xizmatni qo‘shing — usiz mijozlar yozila olmaydi.",
  },
  badge_hidden: { ru: "Скрыта", uz: "Yashirin" },

  // Ещё
  profile: { ru: "Профиль и место", uz: "Profil va joy" },
  schedule: { ru: "График работы", uz: "Ish jadvali" },
  time_off: { ru: "Выходные и отпуска", uz: "Dam olish kunlari" },
  booking_rules: { ru: "Правила записи", uz: "Yozilish qoidalari" },
  your_link: { ru: "Ваша ссылка для клиентов", uz: "Mijozlar uchun havolangiz" },
  link_after_activation: {
    ru: "Ссылка заработает после активации кабинета.",
    uz: "Havola kabinet faollashtirilgandan keyin ishlaydi.",
  },

  // График
  works: { ru: "Работаю", uz: "Ishlayman" },
  day_off: { ru: "Выходной", uz: "Dam olish" },
  with_break: { ru: "Перерыв", uz: "Tanaffus" },
  time_from: { ru: "с", uz: "dan" },
  time_to: { ru: "до", uz: "gacha" },
  save_schedule: { ru: "Сохранить график", uz: "Jadvalni saqlash" },
  schedule_hint: {
    ru: "Новый график действует для новых записей. Уже созданные записи не меняются.",
    uz: "Yangi jadval yangi yozuvlar uchun amal qiladi. Mavjud yozuvlar o‘zgarmaydi.",
  },

  // Выходные
  add_time_off: { ru: "Добавить выходной или отпуск", uz: "Dam olish yoki ta’til qo‘shish" },
  date_from: { ru: "С", uz: "Dan" },
  date_to: { ru: "По", uz: "Gacha" },
  note: { ru: "Комментарий (необязательно)", uz: "Izoh (ixtiyoriy)" },
  no_time_off: { ru: "Выходных не запланировано", uz: "Dam olish kunlari rejalashtirilmagan" },
  conflicts_title: {
    ru: "На эти дни уже есть записи. Перенесите или отмените их, затем отметьте выходной:",
    uz: "Bu kunlarda yozuvlar bor. Ularni ko‘chiring yoki bekor qiling, so‘ng dam olishni belgilang:",
  },

  // Правила записи
  slot_step: { ru: "Шаг времени, мин", uz: "Vaqt qadami, daq" },
  slot_step_hint: {
    ru: "Через сколько минут предлагать время клиенту: 10:00, 10:15, 10:30…",
    uz: "Mijozga vaqtni necha daqiqadan taklif qilish: 10:00, 10:15, 10:30…",
  },
  min_lead: { ru: "Не раньше чем за", uz: "Kamida oldin" },
  min_lead_hint: {
    ru: "Минимальное время между записью и началом визита.",
    uz: "Yozilish va tashrif boshlanishi orasidagi eng kam vaqt.",
  },
  max_advance: { ru: "Запись открыта на, дней вперёд", uz: "Necha kun oldinga yozilish mumkin" },
  lead_none: { ru: "Без ограничения", uz: "Cheklovsiz" },
  minutes_short: { ru: "{m} мин", uz: "{m} daq" },
  hours_short: { ru: "{h} ч", uz: "{h} soat" },

  // Профиль
  display_name: { ru: "Имя для клиентов", uz: "Mijozlar uchun ism" },
  about: { ru: "О себе", uz: "O‘zingiz haqingizda" },
  place: { ru: "Как найти (вход, этаж, ориентиры)", uz: "Qanday topish mumkin (kirish, qavat, mo‘ljal)" },
  arrival_note: { ru: "Что ждёт на месте", uz: "Joyida nima kutadi" },
  arrival_note_hint: {
    ru: "Например: кофе и чай, Wi‑Fi, парковка у входа. Клиент увидит это в напоминании за 2 часа.",
    uz: "Masalan: qahva va choy, Wi‑Fi, kirish oldida avtoturargoh. Mijoz buni 2 soat oldingi eslatmada ko‘radi.",
  },
  reviews: { ru: "Отзывы", uz: "Fikrlar" },
  field_client_reply: { ru: "Ответ клиента", uz: "Mijoz javobi" },
  reply_coming: { ru: "придёт", uz: "keladi" },
  reply_cant_come: { ru: "не сможет прийти", uz: "kela olmaydi" },
  chip_cant_come: { ru: "Не сможет", uz: "Kela olmaydi" },
  cant_come_notice: {
    ru: "Клиент ответил, что не сможет прийти. Запись не отменена — свяжитесь с ним или отмените её.",
    uz: "Mijoz kela olmasligini aytdi. Yozuv bekor qilinmagan — u bilan bog‘laning yoki bekor qiling.",
  },
  address: { ru: "Адрес", uz: "Manzil" },
  map_point: { ru: "Точка на карте: широта и долгота", uz: "Xaritadagi nuqta: kenglik va uzunlik" },
  map_hint: {
    ru: "Например 41.285, 69.203. Координаты видны в Яндекс Картах, если нажать на место.",
    uz: "Masalan 41.285, 69.203. Yandex Xaritada joyni bossangiz, koordinatalar ko‘rinadi.",
  },
  latitude: { ru: "Широта", uz: "Kenglik" },
  longitude: { ru: "Долгота", uz: "Uzunlik" },
  slug: { ru: "Адрес ссылки (латиница, цифры, _)", uz: "Havola manzili (lotin, raqam, _)" },
  photos: { ru: "Фото (до 6)", uz: "Rasmlar (6 tagacha)" },
  add_photo: { ru: "Добавить фото", uz: "Rasm qo‘shish" },

  // Финансы и аналитика (раздел 5)
  period_today: { ru: "Сегодня", uz: "Bugun" },
  period_yesterday: { ru: "Вчера", uz: "Kecha" },
  period_week: { ru: "Неделя", uz: "Hafta" },
  period_month: { ru: "Месяц", uz: "Oy" },
  period_90: { ru: "90 дней", uz: "90 kun" },
  period_custom: { ru: "Свои даты", uz: "O‘z sanalari" },
  income: { ru: "Доход", uz: "Daromad" },
  income_prepayments: { ru: "Предоплаты", uz: "Oldindan to‘lovlar" },
  income_payments: { ru: "Оплаты визитов", uz: "Tashrif to‘lovlari" },
  refunds: { ru: "Возвраты", uz: "Qaytarishlar" },
  refund_clients: { ru: "{n} клиент(ов)", uz: "{n} mijoz" },
  expenses: { ru: "Расходы", uz: "Xarajatlar" },
  profit: { ru: "Прибыль", uz: "Foyda" },
  stats_appointments: { ru: "Записи", uz: "Yozuvlar" },
  stat_completed: { ru: "Завершено", uz: "Yakunlangan" },
  stat_no_show: { ru: "Неявки", uz: "Kelmaganlar" },
  stat_cancelled_client: { ru: "Отменили клиенты", uz: "Mijozlar bekor qildi" },
  stat_cancelled_barber: { ru: "Отменили вы", uz: "Siz bekor qildingiz" },
  stat_expired: { ru: "Истекли без оплаты", uz: "To‘lovsiz muddati o‘tgan" },
  stat_upcoming: { ru: "Ещё не отмечены", uz: "Hali belgilanmagan" },
  average_check: { ru: "Средний чек", uz: "O‘rtacha chek" },
  clients_new: { ru: "Новые клиенты", uz: "Yangi mijozlar" },
  clients_returning: { ru: "Повторные клиенты", uz: "Qaytgan mijozlar" },
  load: { ru: "Загрузка", uz: "Bandlik" },
  load_hint: {
    ru: "Занято {booked} из {working} рабочих часов — по текущему графику.",
    uz: "{working} ish soatidan {booked} band — joriy jadval bo‘yicha.",
  },
  top_by_count: { ru: "Популярные услуги", uz: "Ommabop xizmatlar" },
  top_by_revenue: { ru: "Услуги по доходу", uz: "Daromad bo‘yicha xizmatlar" },
  visits_count: { ru: "{n} виз.", uz: "{n} ta" },
  operations: { ru: "Операции", uz: "Operatsiyalar" },
  no_operations: { ru: "За этот период операций нет", uz: "Bu davrda operatsiyalar yo‘q" },
  op_prepayment: { ru: "Предоплата", uz: "Oldindan to‘lov" },
  op_payment: { ru: "Оплата визита", uz: "Tashrif to‘lovi" },
  op_refund: { ru: "Возврат предоплаты", uz: "Oldindan to‘lov qaytarildi" },
  op_expense: { ru: "Расход", uz: "Xarajat" },
  add_expense: { ru: "Расход", uz: "Xarajat" },
  new_expense: { ru: "Новый расход", uz: "Yangi xarajat" },
  expense_amount: { ru: "Сумма, сум", uz: "Summa, so‘m" },
  expense_category: { ru: "Категория", uz: "Toifa" },
  expense_date: { ru: "Дата", uz: "Sana" },
  expense_comment: { ru: "Комментарий (необязательно)", uz: "Izoh (ixtiyoriy)" },
  cat_rent: { ru: "Аренда", uz: "Ijara" },
  cat_supplies: { ru: "Расходники", uz: "Sarf materiallari" },
  cat_tools: { ru: "Инструменты", uz: "Asboblar" },
  cat_ads: { ru: "Реклама", uz: "Reklama" },
  cat_other: { ru: "Прочее", uz: "Boshqa" },
  delete_expense_confirm: { ru: "Удалить этот расход?", uz: "Bu xarajat o‘chirilsinmi?" },

  // Предоплата (тариф 2)
  prepayment_section: { ru: "Предоплата", uz: "Oldindan to‘lov" },
  card_number: { ru: "Номер карты (16 цифр)", uz: "Karta raqami (16 raqam)" },
  card_holder: { ru: "Имя держателя карты", uz: "Karta egasining ismi" },
  card_hint: {
    ru: "Клиенты увидят номер и имя, чтобы перевести предоплату. При смене карты вам придёт уведомление в бот.",
    uz: "Mijozlar oldindan to‘lov uchun raqam va ismni ko‘radi. Karta o‘zgarsa, botga xabar keladi.",
  },
  payment_window: { ru: "На оплату у клиента {m} минут.", uz: "Mijozda to‘lov uchun {m} daqiqa bor." },
  tariff_1_hint: {
    ru: "Предоплата доступна на тарифе 2 — обратитесь к администратору.",
    uz: "Oldindan to‘lov 2-tarifda mavjud — administratorga murojaat qiling.",
  },
  no_card_warning: {
    ru: "Укажите карту в «Профиль и место» — без неё предоплата не берётся.",
    uz: "«Profil va joy» bo‘limida kartani kiriting — usiz oldindan to‘lov olinmaydi.",
  },
  prepayment_rule: { ru: "Предоплата", uz: "Oldindan to‘lov" },
  prepayment_none: { ru: "Не нужна", uz: "Kerak emas" },
  prepayment_fixed: { ru: "Сумма", uz: "Summa" },
  prepayment_percent: { ru: "Процент", uz: "Foiz" },
  prepayment_value_sum: { ru: "Сумма предоплаты, сум", uz: "Oldindan to‘lov, so‘m" },
  prepayment_value_percent: { ru: "Процент от цены (1–100)", uz: "Narxdan foiz (1–100)" },
  field_prepayment: { ru: "Предоплата", uz: "Oldindan to‘lov" },
  awaiting_until: { ru: "Клиент оплачивает до {time}", uz: "Mijoz {time} gacha to‘laydi" },
  review_title: { ru: "Клиент прислал чек", uz: "Mijoz chek yubordi" },
  review_hint: {
    ru: "Чек — в чате с ботом. Проверьте поступление на карту.",
    uz: "Chek — bot bilan chatda. Kartaga tushganini tekshiring.",
  },
  money_arrived: { ru: "Деньги пришли", uz: "Pul keldi" },
  money_missing: { ru: "Не пришли", uz: "Kelmadi" },
  prepaid: { ru: "внесена", uz: "to‘langan" },
  refunded: { ru: "возвращена", uz: "qaytarilgan" },
  mark_refunded: { ru: "Вернул предоплату", uz: "Oldindan to‘lovni qaytardim" },
} satisfies Record<string, Record<Language, string>>;

export type BarberTextKey = keyof typeof TEXTS;

export function bt(key: BarberTextKey, lang: Language, values: Record<string, string> = {}): string {
  const template = TEXTS[key][lang] ?? TEXTS[key].ru;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? "");
}

/** Дни недели в порядке сервера: 0 — понедельник … 6 — воскресенье. */
export const WEEKDAYS_MONDAY_FIRST: Record<Language, string[]> = {
  ru: ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
  uz: ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"],
};
