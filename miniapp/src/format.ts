/**
 * Даты, время и деньги. Всё время показывается по часам БАРБЕРА (его часовой пояс),
 * а не по часам телефона: клиент может быть в другом городе.
 *
 * Даты без времени передаются строками YYYY-MM-DD; арифметика над ними — в UTC,
 * чтобы переход через сутки не зависел от пояса телефона.
 */

import { MONTHS_GENITIVE, MONTHS_NOMINATIVE, WEEKDAYS_FULL, WEEKDAYS_SHORT, t } from "./i18n";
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

export function endOf(startIso: string, durationMin: number): string {
  return new Date(new Date(startIso).getTime() + durationMin * 60_000).toISOString();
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

/**
 * Момент времени «день + часы:минуты по часам барбера» в виде ISO с часовым поясом.
 * Пример: zonedIso("2026-12-14", "11:00", "Asia/Tashkent") → "2026-12-14T11:00:00+05:00".
 * Сервер принимает только время с поясом, поэтому смещение берём из правил пояса на эту дату.
 */
export function zonedIso(day: string, hhmm: string, timeZone: string): string {
  const roughMoment = new Date(`${day}T${hhmm}:00Z`);
  const zoneName = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "longOffset" })
    .formatToParts(roughMoment)
    .find((part) => part.type === "timeZoneName")?.value;
  // "GMT+05:00" → "+05:00"; для UTC Intl пишет просто "GMT".
  const offset = zoneName && zoneName !== "GMT" ? zoneName.replace("GMT", "") : "+00:00";
  return `${day}T${hhmm}:00${offset}`;
}

/** Первый день месяца (YYYY-MM-01) и число дней в нём. */
export function monthBounds(day: string): { first: string; days: number } {
  const date = new Date(`${day.slice(0, 7)}-01T00:00:00Z`);
  const next = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 1));
  return { first: date.toISOString().slice(0, 10), days: Math.round((next.getTime() - date.getTime()) / 86_400_000) };
}

/** «Январь 2027». */
export function monthTitle(day: string, lang: Language): string {
  const date = new Date(`${day}T00:00:00Z`);
  return `${MONTHS_NOMINATIVE[lang][date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

/** Клетки календаря месяца с понедельника: null — пустая клетка перед первым числом. */
export function monthWeeks(day: string): (string | null)[] {
  const { first, days } = monthBounds(day);
  const blanks = (new Date(`${first}T00:00:00Z`).getUTCDay() + 6) % 7;
  return [...Array<null>(blanks).fill(null), ...Array.from({ length: days }, (_, offset) => addDays(first, offset))];
}

/** «Пн … Вс». */
export function weekdaysMondayFirst(lang: Language): string[] {
  const monday = weekStart("2026-12-14");
  return Array.from({ length: 7 }, (_, index) => weekdayShort(addDays(monday, index), lang));
}

/** Свободное время по частям дня: утро до 12:00, день до 18:00, вечер. Пустых частей нет. */
export function partsOfDay(starts: string[], timeZone: string): { part: "morning" | "afternoon" | "evening"; starts: string[] }[] {
  const partOf = (iso: string) => {
    const hour = Number(timeOf(iso, timeZone).slice(0, 2));
    return hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  };
  return (["morning", "afternoon", "evening"] as const)
    .map((part) => ({ part, starts: starts.filter((iso) => partOf(iso) === part) }))
    .filter((group) => group.starts.length > 0);
}

/** Понедельник недели, в которую входит день. */
export function weekStart(day: string): string {
  const weekday = new Date(`${day}T00:00:00Z`).getUTCDay(); // 0 — воскресенье
  return addDays(day, -((weekday + 6) % 7));
}

/** Сколько часов осталось до начала записи (может быть отрицательным). */
export function hoursUntil(iso: string, now: Date = new Date()): number {
  return (new Date(iso).getTime() - now.getTime()) / HOUR_MS;
}

// Правила клиента (раздел 3.6). Сервер проверяет их сам; здесь — только чтобы не показывать
// заведомо недоступные кнопки.
export const RESCHEDULE_DEADLINE_HOURS = 12;
export const CANCEL_DEADLINE_HOURS = 24;
