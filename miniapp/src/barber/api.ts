/** Запросы кабинета барбера: /api/v1/barber/... Все данные — только этого барбера (RLS на сервере). */

import { request, upload } from "../api";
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
  Photo,
  Profile,
  TimeOff,
  WorkDay,
} from "./types";

const BASE = "/api/v1/barber";

export const barberApi = {
  // Профиль, место, фото
  profile: () => request<Profile>("GET", `${BASE}/profile`),
  updateProfile: (changes: Partial<Profile>) => request<Profile>("PATCH", `${BASE}/profile`, { body: changes }),
  photos: () => request<Photo[]>("GET", `${BASE}/photos`),
  addPhoto: (file: File) => upload<Photo>(`${BASE}/photos`, "image", file),
  deletePhoto: (id: string) => request<void>("DELETE", `${BASE}/photos/${id}`),

  // Услуги
  services: () => request<BarberService[]>("GET", `${BASE}/services`),
  createService: (data: Partial<BarberService>) => request<BarberService>("POST", `${BASE}/services`, { body: data }),
  updateService: (id: string, data: Partial<BarberService>) =>
    request<BarberService>("PATCH", `${BASE}/services/${id}`, { body: data }),
  archiveService: (id: string) => request<void>("DELETE", `${BASE}/services/${id}`),

  // График, выходные, правила записи
  schedule: () => request<{ days: WorkDay[] }>("GET", `${BASE}/schedule`),
  saveSchedule: (days: WorkDay[]) => request<{ days: WorkDay[] }>("PUT", `${BASE}/schedule`, { body: { days } }),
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
