/**
 * Запросы к API BarberOS. Токен сессии хранится только в памяти: при новом открытии
 * Mini App вход выполняется заново по свежему initData от Telegram.
 */

import type { Availability, BarberCard, Language, MyAppointment, Roles, Session, ShopCard, User } from "./types";

/** Ошибка API в едином формате сервера: {"error": {"code", "message", "details"}}. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: unknown,
  ) {
    super(message);
  }
}

let token: string | null = null;
/** Мастер шопа, в чьём кабинете сейчас работает владелец (D56); null — свой кабинет. */
let actingBarber: string | null = null;

export function setActingBarber(workspaceId: string | null): void {
  actingBarber = workspaceId;
}

/** Запрос к API. Экспортирован для модулей кабинета барбера (barber/api.ts). */
export async function request<T>(
  method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE",
  path: string,
  options: { body?: unknown; query?: Record<string, string>; idempotencyKey?: string } = {},
): Promise<T> {
  const url = options.query ? `${path}?${new URLSearchParams(options.query)}` : path;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.idempotencyKey) headers["Idempotency-Key"] = options.idempotencyKey;
  if (actingBarber && path.startsWith("/api/v1/barber/")) headers["X-Shop-Barber"] = actingBarber;

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "network", "Нет соединения с сервером");
  }
  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw toApiError(response.status, payload);
  return payload as T;
}

/** Загрузка файла (multipart/form-data), например фото места. */
export async function upload<T>(path: string, field: string, file: File): Promise<T> {
  const form = new FormData();
  form.append(field, file);
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (actingBarber && path.startsWith("/api/v1/barber/")) headers["X-Shop-Barber"] = actingBarber;
  let response: Response;
  try {
    response = await fetch(path, { method: "POST", headers, body: form });
  } catch {
    throw new ApiError(0, "network", "Нет соединения с сервером");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw toApiError(response.status, payload);
  return payload as T;
}

export function toApiError(status: number, payload: unknown): ApiError {
  const error = (payload as { error?: { code?: string; message?: string; details?: unknown; fields?: unknown } })?.error;
  // details — данные бизнес-ошибки (например, мешающие записи); fields — ошибки полей формы.
  return new ApiError(status, error?.code ?? "error", error?.message ?? "Ошибка сервера", error?.details ?? error?.fields);
}

/** Уникальный ключ для Idempotency-Key: повтор того же запроса не создаст вторую запись. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID().replace(/-/g, "");
}

export const api = {
  async login(initData: string): Promise<Session> {
    const result = await request<{ token: string; user: User; roles: Roles }>("POST", "/api/v1/auth/telegram", {
      body: { init_data: initData },
    });
    token = result.token;
    return { token: result.token, user: result.user, roles: result.roles };
  },

  setLanguage(language: Language): Promise<{ user: User }> {
    return request("PATCH", "/api/v1/auth/me", { body: { language } });
  },

  shop(slug: string): Promise<ShopCard> {
    return request("GET", `/api/v1/client/shops/${encodeURIComponent(slug)}`);
  },

  barber(slug: string): Promise<BarberCard> {
    return request("GET", `/api/v1/client/barbers/${encodeURIComponent(slug)}`);
  },

  availability(slug: string, serviceId: string, dateFrom: string, dateTo: string): Promise<Availability> {
    return request("GET", `/api/v1/client/barbers/${encodeURIComponent(slug)}/availability`, {
      query: { service_id: serviceId, date_from: dateFrom, date_to: dateTo },
    });
  },

  book(slug: string, serviceId: string, startAt: string, idempotencyKey: string, promoCode = ""): Promise<MyAppointment> {
    return request("POST", `/api/v1/client/barbers/${encodeURIComponent(slug)}/appointments`, {
      body: { service_id: serviceId, start_at: startAt, promo_code: promoCode },
      idempotencyKey,
    });
  },

  myAppointments(when: "upcoming" | "past"): Promise<MyAppointment[]> {
    return request("GET", "/api/v1/client/appointments", { query: { when } });
  },

  reschedule(appointmentId: string, startAt: string): Promise<MyAppointment> {
    return request("POST", `/api/v1/client/appointments/${appointmentId}/reschedule`, {
      body: { start_at: startAt },
    });
  },

  /** «Я оплатил»: бот попросит в чате чек; статус сменится, когда чек придёт. */
  claimPayment(appointmentId: string): Promise<MyAppointment> {
    return request("POST", `/api/v1/client/appointments/${appointmentId}/payment-claim`);
  },

  cancel(appointmentId: string): Promise<MyAppointment> {
    return request("POST", `/api/v1/client/appointments/${appointmentId}/cancel`, { body: {} });
  },
};
