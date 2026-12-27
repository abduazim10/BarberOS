/** Запросы кабинета барбера: /api/v1/barber/... Все данные — только этого барбера (RLS на сервере). */

import { request, upload } from "../api";
import type { ReviewsPayload } from "../reviews";
import type { Availability } from "../types";
import type {
  Analytics,
  BarberAppointment,
  BarberClient,
  BarberService,
  BookingSettings,
  ClientHistory,
  Expense,
  Operation,
  Page,
  PayType,
  Promo,
  Photo,
  Profile,
  Shop,
  ShopClient,
  ShopReport,
  TimeOff,
  WorkDay,
} from "./types";

const BASE = "/api/v1/barber";

export const barberApi = {
  // Профиль, место, фото
  profile: () => request<Profile>("GET", `${BASE}/profile`),
  updateProfile: (changes: Partial<Profile>) => request<Profile>("PATCH", `${BASE}/profile`, { body: changes }),
  mapPoint: (link: string) => request<{ latitude: string; longitude: string }>("POST", `${BASE}/map-point`, { body: { link } }),
  photos: () => request<Photo[]>("GET", `${BASE}/photos`),
  reviews: () => request<ReviewsPayload>("GET", `${BASE}/reviews`),
  addPhoto: (file: File) => upload<Photo>(`${BASE}/photos`, "image", file),
  deletePhoto: (id: string) => request<void>("DELETE", `${BASE}/photos/${id}`),

  // Услуги
  services: () => request<BarberService[]>("GET", `${BASE}/services`),
  createService: (data: Partial<BarberService>) => request<BarberService>("POST", `${BASE}/services`, { body: data }),
  updateService: (id: string, data: Partial<BarberService>) =>
    request<BarberService>("PATCH", `${BASE}/services/${id}`, { body: data }),
  setServicePhoto: (id: string, file: File) => upload<BarberService>(`${BASE}/services/${id}/photo`, "image", file),
  deleteServicePhoto: (id: string) => request<BarberService>("DELETE", `${BASE}/services/${id}/photo`),
  archiveService: (id: string) => request<void>("DELETE", `${BASE}/services/${id}`),

  // График, выходные, правила записи
  schedule: () => request<{ days: WorkDay[] }>("GET", `${BASE}/schedule`),
  saveSchedule: (days: WorkDay[]) => request<{ days: WorkDay[] }>("PUT", `${BASE}/schedule`, { body: { days } }),
  promos: () => request<Promo[]>("GET", `${BASE}/promos`),
  addPromo: (data: Omit<Promo, "id" | "is_active">) => request<Promo>("POST", `${BASE}/promos`, { body: data }),
  updatePromo: (id: string, changes: Partial<Promo>) => request<Promo>("PATCH", `${BASE}/promos/${id}`, { body: changes }),
  deletePromo: (id: string) => request<void>("DELETE", `${BASE}/promos/${id}`),
  timeOff: () => request<TimeOff[]>("GET", `${BASE}/time-off`),
  addTimeOff: (data: Omit<TimeOff, "id">) => request<TimeOff>("POST", `${BASE}/time-off`, { body: data }),
  deleteTimeOff: (id: string) => request<void>("DELETE", `${BASE}/time-off/${id}`),
  bookingSettings: () => request<BookingSettings>("GET", `${BASE}/booking-settings`),
  updateBookingSettings: (data: Partial<BookingSettings>) =>
    request<BookingSettings>("PATCH", `${BASE}/booking-settings`, { body: data }),

  // Клиенты
  clients: (query: string) => request<Page<BarberClient>>("GET", `${BASE}/clients`, { query: query ? { q: query } : {} }),
  client: (id: string) => request<BarberClient>("GET", `${BASE}/clients/${id}`),
  createClient: (name: string, phone: string) =>
    request<BarberClient>("POST", `${BASE}/clients`, { body: { name, phone } }),
  updateClient: (id: string, data: Partial<BarberClient>) =>
    request<BarberClient>("PATCH", `${BASE}/clients/${id}`, { body: data }),
  clientHistory: (id: string) => request<ClientHistory>("GET", `${BASE}/clients/${id}/appointments`),
  clientLink: (id: string) => request<{ start_payload: string; url: string | null }>("POST", `${BASE}/clients/${id}/link`),
  unlinkClient: (id: string) => request<BarberClient>("POST", `${BASE}/clients/${id}/unlink`),
  setClientBlocked: (id: string, blocked: boolean) =>
    request<BarberClient>("POST", `${BASE}/clients/${id}/${blocked ? "block" : "unblock"}`),

  // Финансы
  analytics: (dateFrom: string, dateTo: string) =>
    request<Analytics>("GET", `${BASE}/analytics`, { query: { date_from: dateFrom, date_to: dateTo } }),
  operations: (dateFrom: string, dateTo: string) =>
    request<Operation[]>("GET", `${BASE}/operations`, { query: { date_from: dateFrom, date_to: dateTo } }),
  addExpense: (data: Omit<Expense, "id">) => request<Expense>("POST", `${BASE}/expenses`, { body: data }),
  deleteExpense: (id: string) => request<void>("DELETE", `${BASE}/expenses/${id}`),

  // Excel с базой клиентов приходит в чат с ботом (3.16, п. 7)
  broadcasts: () =>
    request<{ left_today: number; reachable: number; recent: { id: string; text: string; recipients: number; created_at: string }[] }>(
      "GET",
      `${BASE}/broadcasts`,
    ),
  sendBroadcast: (text: string, clientIds?: string[]) =>
    request<{ id: string; recipients: number }>("POST", `${BASE}/broadcasts`, { body: clientIds ? { text, client_ids: clientIds } : { text } }),
  exportClients: () => request<{ status: string; clients: number }>("POST", `${BASE}/clients/export`),

  // Барбершоп — только владелец (3.16)
  shop: () => request<Shop>("GET", `${BASE}/shop`),
  updateShop: (changes: Partial<Pick<Shop, "slug" | "display_name" | "description" | "address" | "notify_summary" | "notify_other_bookings">>) =>
    request<Shop>("PATCH", `${BASE}/shop`, { body: changes }),
  setShopPhoto: (file: File) => upload<Shop>(`${BASE}/shop/photo`, "image", file),
  deleteShopPhoto: () => request<Shop>("DELETE", `${BASE}/shop/photo`),
  shopInvite: () => request<{ url: string; expires_at: string }>("POST", `${BASE}/shop/invites`),
  removeShopBarber: (workspaceId: string) => request<Shop>("POST", `${BASE}/shop/barbers/${workspaceId}/remove`),
  setBarberPay: (workspaceId: string, payType: PayType, payValue: string) =>
    request<{ pay_type: PayType; pay_value: string }>("PUT", `${BASE}/shop/barbers/${workspaceId}/pay`, {
      body: { pay_type: payType, pay_value: payValue || "0" },
    }),
  payBarber: (workspaceId: string, dateFrom: string, dateTo: string) =>
    request<Expense>("POST", `${BASE}/shop/barbers/${workspaceId}/payout`, { query: { date_from: dateFrom, date_to: dateTo } }),
  shopReport: (dateFrom: string, dateTo: string) =>
    request<ShopReport>("GET", `${BASE}/shop/analytics`, { query: { date_from: dateFrom, date_to: dateTo } }),
  shopExpenses: (dateFrom: string, dateTo: string) =>
    request<Expense[]>("GET", `${BASE}/shop/expenses`, { query: { date_from: dateFrom, date_to: dateTo } }),
  addShopExpense: (data: Omit<Expense, "id">) => request<Expense>("POST", `${BASE}/shop/expenses`, { body: data }),
  deleteShopExpense: (id: string) => request<void>("DELETE", `${BASE}/shop/expenses/${id}`),
  shopClients: (query: string) =>
    request<{ count: number; results: ShopClient[] }>("GET", `${BASE}/shop/clients`, { query: query ? { q: query } : {} }),
  exportShopClients: () => request<{ status: string; clients: number }>("POST", `${BASE}/shop/clients/export`),

  // Записи
  appointments: (dateFrom: string, dateTo: string) =>
    request<BarberAppointment[]>("GET", `${BASE}/appointments`, { query: { date_from: dateFrom, date_to: dateTo } }),
  availability: (serviceId: string, dateFrom: string, dateTo: string) =>
    request<Availability>("GET", `${BASE}/availability`, {
      query: { service_id: serviceId, date_from: dateFrom, date_to: dateTo },
    }),
  createAppointment: (clientId: string, serviceId: string, startAt: string, idempotencyKey: string) =>
    request<BarberAppointment>("POST", `${BASE}/appointments`, {
      body: { client_id: clientId, service_id: serviceId, start_at: startAt },
      idempotencyKey,
    }),
  reschedule: (id: string, startAt: string) =>
    request<BarberAppointment>("POST", `${BASE}/appointments/${id}/reschedule`, { body: { start_at: startAt } }),
  cancel: (id: string, reason: string) =>
    request<BarberAppointment>("POST", `${BASE}/appointments/${id}/cancel`, { body: { reason } }),
  decidePayment: (id: string, arrived: boolean) =>
    request<BarberAppointment>("POST", `${BASE}/appointments/${id}/payment`, { body: { arrived } }),
  markRefunded: (id: string) => request<BarberAppointment>("POST", `${BASE}/appointments/${id}/refund`),
  markAttendance: (id: string, came: boolean, paymentMethod: "" | "cash" | "card") =>
    request<BarberAppointment>("POST", `${BASE}/appointments/${id}/attendance`, {
      body: { came, payment_method: paymentMethod },
    }),
};
