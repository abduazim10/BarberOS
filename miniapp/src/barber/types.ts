/** Данные кабинета барбера (см. README, раздел «API кабинета барбера»). */

import type { Theme } from "../theme";
import type { AppointmentStatus } from "../types";

export interface Profile {
  slug: string;
  /** Интерфейс мастера и его клиентов (D62); "" — ещё не выбран. */
  theme: Theme | "";
  display_name: string;
  description: string;
  place_description: string;
  /** «Что ждёт на месте» — в напоминании за 2 часа (D38). */
  arrival_note: string;
  address: string;
  latitude: string | null;
  longitude: string | null;
  timezone: string;
  status: "pending_activation" | "active" | "stopped" | "pending_deletion";
  active_until: string | null;
  client_link: string | null;
  plan: { code: string; has_prepayment: boolean } | null;
  /** Сфера по тарифу: мастеру и салону — «Рассвет» и «Нюд», барберам — «Ночь» и «День» (D71). */
  is_salon: boolean;
  card_number: string;
  card_holder: string;
  /** Сколько минут клиент держит время при оплате (меняет админ). */
  payment_window_min: number;
  /** Владелец барбершопа видит раздел «Барбершоп» (3.16). */
  is_shop_owner: boolean;
}

/** Барбершоп владельца: состав, ссылка, уведомления. */
export interface Shop {
  id: string;
  slug: string;
  display_name: string;
  description: string;
  address: string;
  /** Обложка страницы салона (D62). */
  photo: string | null;
  max_barbers: number;
  barbers_count: number;
  notify_summary: boolean;
  notify_other_bookings: boolean;
  link: string | null;
  barbers: { workspace_id: string; display_name: string; slug: string; status: Profile["status"]; is_owner: boolean }[];
}

/** Статистика ссылки за период: открыли, поделились номером, записались сами (D55). */
export interface LinkStats {
  opened: number;
  registered: number;
  booked: number;
}

export type DiscountKind = "percent" | "fixed";

export interface Promo {
  id: string;
  title: string;
  code: string;
  kind: DiscountKind;
  value: string;
  service: string | null;
  starts_on: string | null;
  ends_on: string | null;
  is_active: boolean;
}

export interface ShopBarberStats {
  workspace_id: string;
  display_name: string;
  slug: string;
  is_owner: boolean;
  left: boolean;
  income: string;
  expenses: string;
  profit: string;
  appointments: number;
  completed: number;
  no_show: number;
  cancelled: number;
  clients: number;
  link: LinkStats;
  /** Оплата мастера (D57); null — у владельца шопа. */
  pay: BarberPay | null;
}

export type PayType = "" | "percent" | "fixed";

export interface BarberPay {
  type: PayType;
  value: string;
  earned: string;
  paid: string;
  due: string;
}

export interface ShopReport {
  period: { date_from: string; date_to: string };
  totals: {
    salaries_due: string;
    income: string;
    refunds: string;
    barber_expenses: string;
    shop_expenses: string;
    profit: string;
    appointments: number;
    completed: number;
    cancelled: number;
    no_show: number;
    clients: number;
  };
  leaders: { clients: string | null; income: string | null; cancelled: string | null };
  barbers: ShopBarberStats[];
  shop_link: LinkStats;
}

export interface ShopClient {
  id: string;
  barber: string;
  name: string;
  phone: string;
  visits: number;
  last_visit: string | null;
}

export interface Photo {
  id: string;
  url: string;
  sort_order: number;
}

export interface BarberService {
  id: string;
  name: string;
  description: string;
  category: string;
  photo: string | null;
  price: string;
  duration_min: number;
  buffer_before_min: number;
  buffer_after_min: number;
  prepayment_type: "none" | "fixed" | "percent";
  prepayment_value: string | null;
  is_active: boolean;
  sort_order: number;
}

export interface WorkDay {
  weekday: number; // 0 — понедельник … 6 — воскресенье
  start_time: string; // "10:00:00"
  end_time: string;
  break_start: string | null;
  break_end: string | null;
}

export interface TimeOff {
  id: string;
  starts_on: string;
  ends_on: string;
  note: string;
}

export interface BookingSettings {
  slot_step_min: number;
  min_lead_min: number;
  max_advance_days: number;
  /** Через сколько недель звать клиента снова (D61); 0 — не писать. */
  comeback_weeks: number;
}

export interface ClientShort {
  id: string;
  name: string;
  phone: string;
  has_telegram: boolean;
}

export interface BarberClient {
  id: string;
  name: string;
  phone: string;
  phone_source: "" | "telegram" | "barber";
  notes: string;
  is_blocked: boolean;
  created_by: "client" | "barber";
  has_telegram: boolean;
  has_active_link: boolean;
  linked_at: string | null;
  created_at: string;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface BarberAppointment {
  id: string;
  client: ClientShort;
  service_id: string;
  service_name: string;
  service_photo: string | null;
  price: string;
  duration_min: number;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  created_by: "client" | "barber";
  cancelled_by: "" | "client" | "barber" | "system";
  cancel_reason: string;
  version: number;
  payment_method: "" | "cash" | "card";
  attendance_marked_at: string | null;
  prepayment_amount: string | null;
  hold_expires_at: string | null;
  payment_claimed_at: string | null;
  prepayment_paid: boolean;
  prepayment_refunded: boolean;
  /** Ответ клиента на «Получится прийти?» за сутки (D37); "" — не отвечал. */
  client_reply: "" | "coming" | "cant_come";
  client_replied_at: string | null;
}

export interface ClientHistory {
  visits: number;
  no_shows: number;
  total_spent: string;
  appointments: BarberAppointment[];
}

export interface ServiceStat {
  service_id: string;
  name: string;
  count: number;
  revenue: string;
}

/** Финансы и метрики за период (раздел 5.2). Суммы — целые сумы строкой. */
export interface Analytics {
  period: { date_from: string; date_to: string };
  income: string;
  income_prepayments: string;
  income_payments: string;
  refunds: { amount: string; clients: number };
  expenses: string;
  profit: string;
  appointments: {
    total: number;
    completed: number;
    no_show: number;
    cancelled_by_client: number;
    cancelled_by_barber: number;
    expired: number;
    upcoming: number;
  };
  average_check: string;
  /** Скидки и промокоды завершённых визитов — недополученный доход (D58). */
  discounts: string;
  clients: { new: number; returning: number };
  load: { booked_minutes: number; working_minutes: number; percent: number };
  top_services: { by_count: ServiceStat[]; by_revenue: ServiceStat[] };
  link: LinkStats;
}

export type ExpenseCategory = "rent" | "supplies" | "tools" | "ads" | "salary" | "other";

export interface Expense {
  id: string;
  amount: string;
  category: ExpenseCategory;
  occurred_on: string;
  comment: string;
}

/** Строка списка операций: деньги по записям или расход. */
export interface Operation {
  id: string;
  type: "prepayment" | "payment" | "refund" | "expense";
  amount: string;
  at: string; // ISO-время операции или дата расхода
  method?: "card_transfer" | "cash" | "card";
  client?: string;
  service?: string;
  appointment_id?: string | null;
  category?: ExpenseCategory;
  comment?: string;
}
