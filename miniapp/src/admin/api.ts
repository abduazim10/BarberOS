/** Запросы админ-панели: /api/v1/admin/... Сервер пускает только админа с админской сессией. */

import { request } from "../api";

const BASE = "/api/v1/admin";

export type BarberStatus = "pending_activation" | "active" | "stopped" | "pending_deletion";
export type PlanCode = "TARIFF_1" | "TARIFF_2";
export type PrepaymentType = "none" | "fixed" | "percent";

export interface AdminBarber {
  id: string;
  slug: string;
  display_name: string;
  owner: { telegram_id: number; name: string; username: string; phone: string };
  status: BarberStatus;
  plan: PlanCode | null;
  active_until: string | null;
  stopped_at: string | null;
  created_at: string;
  payment_window_min: number;
  has_card: boolean;
  timezone: string;
}

export interface AdminService {
  id: string;
  name: string;
  price: string;
  prepayment_type: PrepaymentType;
  prepayment_value: string | null;
}

export interface AdminInvite {
  id: string;
  created_at: string;
  expires_at: string;
  status: "active" | "used" | "expired";
  used_by: string;
  workspace_slug: string;
}

export interface AdminPlan {
  code: PlanCode;
  name: string;
  price: string;
  has_prepayment: boolean;
}

export interface AuditEntry {
  id: string;
  created_at: string;
  action: string;
  actor_telegram_id: number | null;
  workspace_id: string | null;
  details: Record<string, unknown>;
}

export const adminApi = {
  barbers: (status?: BarberStatus) =>
    request<AdminBarber[]>("GET", `${BASE}/barbers`, { query: status ? { status } : {} }),
  barber: (id: string) => request<AdminBarber & { services: AdminService[] }>("GET", `${BASE}/barbers/${id}`),
  action: (id: string, action: string, body: Record<string, unknown> = {}) =>
    request<AdminBarber | { status: string }>("POST", `${BASE}/barbers/${id}/${action}`, { body }),
  setPrepayment: (barberId: string, serviceId: string, type: PrepaymentType, value: string | null) =>
    request<AdminService>("PATCH", `${BASE}/barbers/${barberId}/services/${serviceId}`, {
      body: { prepayment_type: type, prepayment_value: value },
    }),
  invites: () => request<AdminInvite[]>("GET", `${BASE}/invites`),
  createInvite: () => request<{ url: string; expires_at: string }>("POST", `${BASE}/invites`),
  plans: () => request<AdminPlan[]>("GET", `${BASE}/plans`),
  setPlanPrice: (code: PlanCode, price: string) =>
    request<AdminPlan>("PATCH", `${BASE}/plans/${code}`, { body: { price } }),
  audit: (page: number) =>
    request<{ count: number; next: string | null; results: AuditEntry[] }>("GET", `${BASE}/audit`, {
      query: { page: String(page) },
    }),
};
