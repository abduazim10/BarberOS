/** Тексты админ-панели на русском и узбекском (латиница). */

import type { Language } from "../types";

const TEXTS = {
  tab_barbers: { ru: "Мастера", uz: "Masterlar" },
  tab_invites: { ru: "Приглашения", uz: "Takliflar" },
  tab_plans: { ru: "Тарифы", uz: "Tariflar" },
  tab_journal: { ru: "Журнал", uz: "Jurnal" },
  title: { ru: "Админ-панель", uz: "Admin panel" },

  filter_all: { ru: "Все", uz: "Hammasi" },
  status_pending_activation: { ru: "Ждёт активации", uz: "Faollashtirish kutilmoqda" },
  status_active: { ru: "Активен", uz: "Faol" },
  status_stopped: { ru: "Остановлен", uz: "To‘xtatilgan" },
  status_pending_deletion: { ru: "На удаление", uz: "O‘chirish navbatida" },
  no_barbers: { ru: "Мастеров нет", uz: "Masterlar yo‘q" },
  until: { ru: "до {date}", uz: "{date} gacha" },
  overdue: { ru: "срок истёк", uz: "muddati o‘tgan" },
  days_left: { ru: "осталось {n} дн.", uz: "{n} kun qoldi" },

  owner: { ru: "Владелец", uz: "Egasi" },
  phone: { ru: "Телефон", uz: "Telefon" },
  plan: { ru: "Тариф", uz: "Tarif" },
  active_until: { ru: "Активен до", uz: "Faol muddati" },
  payment_window: { ru: "Время на оплату", uz: "To‘lov vaqti" },
  card: { ru: "Карта для предоплаты", uz: "Oldindan to‘lov kartasi" },
  yes: { ru: "указана", uz: "kiritilgan" },
  no: { ru: "не указана", uz: "kiritilmagan" },
  minutes: { ru: "{n} мин", uz: "{n} daq" },
  plan_TARIFF_1: { ru: "Барбер", uz: "Barber" },
  plan_TARIFF_2: { ru: "Барбер с предоплатой", uz: "Barber, oldindan to‘lov bilan" },
  plan_MASTER_1: { ru: "Мастер", uz: "Master" },
  plan_MASTER_2: { ru: "Мастер с предоплатой", uz: "Master, oldindan to‘lov bilan" },
  plan_SHOP_1: { ru: "Барбершоп", uz: "Barbershop" },
  plan_SHOP_2: { ru: "Барбершоп с предоплатой", uz: "Barbershop, oldindan to‘lov bilan" },
  plan_SALON_1: { ru: "Салон", uz: "Salon" },
  invite_kind_barber: { ru: "Барбер", uz: "Barber" },
  invite_kind_master: { ru: "Мастер", uz: "Master" },
  invite_kind_shop: { ru: "Барбершоп", uz: "Barbershop" },
  invite_kind_salon: { ru: "Салон", uz: "Salon" },
  max_barbers: { ru: "Сколько мастеров в команде", uz: "Jamoada nechta master" },
  shop_owner: { ru: "владелец", uz: "egasi" },
  shop_member: { ru: "мастер", uz: "master" },
  shop_barbers_count: { ru: "Мастеров: {n} из {max}", uz: "Masterlar: {n} / {max}" },
  shop_monthly_price: { ru: "К оплате в месяц: {price} (5 мастеров включены, каждый следующий +35 000)", uz: "Oyiga to‘lov: {price} (5 master kiritilgan, har bir keyingisi +35 000)" },
  shop_managed_hint: {
    ru: "Подписка этого мастера меняется в карточке владельца.",
    uz: "Bu masterning obunasi egasining kartasida o‘zgartiriladi.",
  },
  invite_to_shop: { ru: "Пригласить мастера", uz: "Master taklif qilish" },
  leave_shop: { ru: "Убрать из команды", uz: "Jamoadan chiqarish" },
  left_shop: { ru: "Ушёл из команды", uz: "Jamoadan ketgan" },

  activate_title: { ru: "Активация", uz: "Faollashtirish" },
  activate: { ru: "Активировать", uz: "Faollashtirish" },
  resume: { ru: "Возобновить", uz: "Qayta tiklash" },
  extend_title: { ru: "Продление", uz: "Uzaytirish" },
  plus_1: { ru: "+1 месяц", uz: "+1 oy" },
  plus_3: { ru: "+3 месяца", uz: "+3 oy" },
  until_date: { ru: "До даты", uz: "Sanagacha" },
  extend_to_date: { ru: "Продлить до даты", uz: "Sanagacha uzaytirish" },
  save: { ru: "Сохранить", uz: "Saqlash" },
  saved: { ru: "Сохранено", uz: "Saqlandi" },
  stop: { ru: "Остановить", uz: "To‘xtatish" },
  delete: { ru: "Удалить данные", uz: "Ma’lumotlarni o‘chirish" },
  confirm_in_bot: {
    ru: "Подтвердите действие кнопкой в чате с ботом (10 минут).",
    uz: "Amalni bot bilan chatdagi tugma orqali tasdiqlang (10 daqiqa).",
  },
  export: { ru: "Экспорт в Excel", uz: "Excel’ga eksport" },
  export_sent: { ru: "Файл отправлен в чат с ботом.", uz: "Fayl bot bilan chatga yuborildi." },
  services_title: { ru: "Предоплата по услугам", uz: "Xizmatlar bo‘yicha oldindan to‘lov" },
  reviews_title: { ru: "Отзывы клиентов", uz: "Mijozlar fikrlari" },
  review_hide: { ru: "Скрыть", uz: "Yashirish" },
  review_show: { ru: "Вернуть", uz: "Qaytarish" },
  prepayment_none: { ru: "Нет", uz: "Yo‘q" },
  prepayment_fixed: { ru: "Сумма", uz: "Summa" },
  prepayment_percent: { ru: "%", uz: "%" },

  create_invite: { ru: "Создать приглашение", uz: "Taklif yaratish" },
  invite_hint: {
    ru: "Ссылка одноразовая, действует 7 дней. Её показываем только сейчас — отправьте её тому, кого приглашаете.",
    uz: "Havola bir martalik, 7 kun amal qiladi. U faqat hozir ko‘rsatiladi — uni taklif qilinayotgan odamga yuboring.",
  },
  share: { ru: "Поделиться", uz: "Ulashish" },
  copy: { ru: "Скопировать", uz: "Nusxalash" },
  copied: { ru: "Скопировано", uz: "Nusxalandi" },
  invite_active: { ru: "Действует", uz: "Amal qiladi" },
  invite_used: { ru: "Использовано", uz: "Ishlatilgan" },
  invite_expired: { ru: "Истекло", uz: "Muddati o‘tgan" },
  no_invites: { ru: "Приглашений ещё не было", uz: "Takliflar hali bo‘lmagan" },

  plan_price: { ru: "Цена в месяц, сум", uz: "Oylik narx, so‘m" },
  plans_hint: {
    ru: "Цены справочные: оплату подписки вы принимаете сами.",
    uz: "Narxlar ma’lumot uchun: obuna to‘lovini o‘zingiz qabul qilasiz.",
  },

  no_events: { ru: "Записей в журнале нет", uz: "Jurnalda yozuvlar yo‘q" },
  load_more: { ru: "Показать ещё", uz: "Yana ko‘rsatish" },
  not_admin: { ru: "Нет доступа к админ-панели.", uz: "Admin panelga kirish yo‘q." },
} satisfies Record<string, Record<Language, string>>;

export type AdminTextKey = keyof typeof TEXTS;

export function at(key: AdminTextKey, lang: Language, values: Record<string, string> = {}): string {
  const template = TEXTS[key][lang] ?? TEXTS[key].ru;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? "");
}

/** Понятные подписи событий журнала. Неизвестные показываются кодом. */
export const AUDIT_LABELS: Record<string, { ru: string; uz: string }> = {
  "admin.activated": { ru: "Активация", uz: "Faollashtirish" },
  "admin.extended": { ru: "Продление", uz: "Uzaytirish" },
  "admin.resumed": { ru: "Возобновление", uz: "Qayta tiklash" },
  "admin.plan_changed": { ru: "Смена тарифа", uz: "Tarif o‘zgardi" },
  "admin.payment_window_changed": { ru: "Время на оплату", uz: "To‘lov vaqti" },
  "admin.stop_requested": { ru: "Запрос остановки", uz: "To‘xtatish so‘rovi" },
  "admin.stopped": { ru: "Остановка", uz: "To‘xtatildi" },
  "admin.delete_requested": { ru: "Запрос удаления", uz: "O‘chirish so‘rovi" },
  "admin.deleted": { ru: "Удаление данных", uz: "Ma’lumotlar o‘chirildi" },
  "admin.exported": { ru: "Экспорт", uz: "Eksport" },
  "admin.plan_price_changed": { ru: "Цена тарифа", uz: "Tarif narxi" },
  "admin.service_prepayment_changed": { ru: "Предоплата услуги", uz: "Xizmat oldindan to‘lovi" },
  "system.queued_for_deletion": { ru: "В очередь на удаление (14 дней)", uz: "O‘chirish navbatiga (14 kun)" },
};
