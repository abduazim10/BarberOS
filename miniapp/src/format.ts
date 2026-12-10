/**
 * Даты, время и деньги. Всё время показывается по часам БАРБЕРА (его часовой пояс),
 * а не по часам телефона: клиент может быть в другом городе.
 *
 * Даты без времени передаются строками YYYY-MM-DD; арифметика над ними — в UTC,
 * чтобы переход через сутки не зависел от пояса телефона.
 */

import { MONTHS_GENITIVE, WEEKDAYS_FULL, WEEKDAYS_SHORT, t } from "./i18n";
import type { Language } from "./types";

const HOUR_MS = 60 * 60 * 1000;

/** Сегодняшняя дата (YYYY-MM-DD) в часовом поясе барбера. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  // Формат en-CA даёт ровно YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

export function addDays(day: string, count: number): string {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

/** Дата момента времени (YYYY-MM-DD) по часам барбера. */
export function dayOf(iso: string, timeZone: string): string {
  return todayIn(timeZone, new Date(iso));
}

/** «11:00» по часам барбера. */
export function timeOf(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat("ru-RU", { timeZone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(
    new Date(iso),
  );
}

export function timeRange(startIso: string, endIso: string, timeZone: string): string {
  return `${timeOf(startIso, timeZone)}–${timeOf(endIso, timeZone)}`;
}

/** «Четверг, 10 декабря» / «Payshanba, 10 dekabr»; для сегодняшнего дня — «Сегодня, 10 декабря». */
export function dayTitle(day: string, lang: Language, today?: string): string {
  const date = new Date(`${day}T00:00:00Z`);
  const weekday = day === today ? t("today", lang) : WEEKDAYS_FULL[lang][date.getUTCDay()];
  return `${weekday}, ${date.getUTCDate()} ${MONTHS_GENITIVE[lang][date.getUTCMonth()]}`;
}

export function weekdayShort(day: string, lang: Language): string {
  return WEEKDAYS_SHORT[lang][new Date(`${day}T00:00:00Z`).getUTCDay()];
}

export function dayNumber(day: string): string {
  return String(new Date(`${day}T00:00:00Z`).getUTCDate());
}

/** «120 000 сум» — пробелы между тысячами, без копеек (в UZS их не используют). */
export function formatPrice(value: string, lang: Language): string {
  const amount = Math.round(Number(value));
  const grouped = String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return `${grouped} ${t("currency", lang)}`;
}

/** «45 мин», «1 ч», «1 ч 30 мин». */
export function formatDuration(minutes: number, lang: Language): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const parts: string[] = [];
  if (hours) parts.push(t("hours", lang, { h: String(hours) }));
  if (rest || !hours) parts.push(t("minutes", lang, { m: String(rest) }));
  return parts.join(" ");
}

/** Сколько часов осталось до начала записи (может быть отрицательным). */
export function hoursUntil(iso: string, now: Date = new Date()): number {
  return (new Date(iso).getTime() - now.getTime()) / HOUR_MS;
}

// Правила клиента (раздел 3.6). Сервер проверяет их сам; здесь — только чтобы не показывать
// заведомо недоступные кнопки.
export const RESCHEDULE_DEADLINE_HOURS = 12;
export const CANCEL_DEADLINE_HOURS = 24;
