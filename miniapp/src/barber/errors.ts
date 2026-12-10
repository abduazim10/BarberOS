import { ApiError } from "../api";
import { errorText } from "../i18n";
import type { Language } from "../types";

/** Понятный текст ошибки: для ошибок формы — первое сообщение о поле, иначе — общий текст. */
export function describeError(error: unknown, lang: Language): string {
  if (!(error instanceof ApiError)) return errorText("error", "", lang);
  if (error.code === "validation_error" && error.details && typeof error.details === "object") {
    const first = Object.values(error.details as Record<string, unknown>)[0];
    const message = Array.isArray(first) ? first[0] : first;
    if (typeof message === "string" && lang === "ru") return message;
  }
  return errorText(error.code, error.message, lang);
}

/** Мешающие записи из ошибки time_off_conflicts (раздел 4.4). */
export function conflictingAppointments(error: unknown): { id: string; start_at: string; client: string; service: string }[] {
  if (!(error instanceof ApiError) || error.code !== "time_off_conflicts") return [];
  const details = error.details as { appointments?: { id: string; start_at: string; client: string; service: string }[] };
  return details?.appointments ?? [];
}
