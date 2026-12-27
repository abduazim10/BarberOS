/** Данные, которые приходят от API (см. README, раздел «API клиента»). */

import type { Theme } from "./theme";

export type Language = "ru" | "uz";

export interface User {
  id: string;
  telegram_id: number;
  first_name: string;
  language: Language;
  has_verified_phone: boolean;
}

export interface Roles {
  is_admin: boolean;
  /** Кабинет барбера, если пользователь — барбер. */
  barber: {
    workspace_id: string;
    slug: string;
    status: "pending_activation" | "active" | "stopped" | "pending_deletion";
    /** Барбершоп (3.16): владелец видит раздел шопа. */
    shop: { id: string; name: string; is_owner: boolean } | null;
  } | null;
}

export interface Session {
  token: string;
  user: User;
  roles: Roles;
}

export interface Service {
  id: string;
  name: string;
  description: string;
  /** Раздел («Волосы», «Ногти»); пусто — без раздела. */
  category: string;
  photo: string | null;
  price: string;
  /** Цена со скидкой без промокода сегодня (D58); null — скидки нет. */
  sale_price: string | null;
  duration_min: number;
  /** Сколько внести заранее (тариф 2); null — предоплата не нужна. Считает сервер. */
  prepayment_amount: string | null;
}

export interface BarberCard {
  slug: string;
  theme: Theme;
  display_name: string;
  description: string;
  place_description: string;
  address: string;
  latitude: string | null;
  longitude: string | null;
  timezone: string;
  photos: string[];
  services: Service[];
  /** Средняя оценка; null — оценок пока меньше пяти (D40). */
  rating: { average: string | null; count: number } | null;
}

/** Барбершоп для клиента: барберы по убыванию свободного времени (D48). */
export interface ShopCard {
  slug: string;
  theme: Theme;
  photo: string | null;
  display_name: string;
  description: string;
  address: string;
  from_price: string | null;
  barbers: {
    slug: string;
    display_name: string;
    description: string;
    photo: string | null;
    from_price: string;
    free_slots: number;
    rating: { average: string | null; count: number } | null;
  }[];
}

export interface AvailabilityDay {
  date: string; // YYYY-MM-DD по часам барбера
  starts: string[]; // ISO-время с часовым поясом
}

export interface Availability {
  timezone: string;
  days: AvailabilityDay[];
}

export type AppointmentStatus =
  | "awaiting_payment"
  | "payment_review"
  | "confirmed"
  | "completed"
  | "no_show"
  | "cancelled"
  | "expired";

export interface MyAppointment {
  id: string;
  barber: { slug: string; display_name: string; timezone: string };
  service_id: string;
  service_name: string;
  /** Уже со скидкой; discount — сколько скинули (D58). */
  price: string;
  discount: string;
  duration_min: number;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  cancelled_by: "" | "client" | "barber" | "system";
  cancel_reason: string;
  /** Остался ли у клиента перенос этой записи (переносить можно один раз). */
  can_reschedule: boolean;
  prepayment_amount: string | null;
  /** До какого момента нужно оплатить (статус «ожидает оплаты»). */
  hold_expires_at: string | null;
  /** Реквизиты для перевода — только пока запись ждёт оплату. */
  payment: { card_number: string; card_holder: string } | null;
}
