/**
 * Периоды для финансов (раздел 5.2, решение D26): неделя и месяц — календарные
 * (с понедельника, с 1-го числа), стрелки листают предыдущие и следующие.
 * Все даты — строки YYYY-MM-DD по часам барбера.
 */

import { addDays, monthBounds, weekStart } from "../format";

export type Preset = "today" | "yesterday" | "week" | "month" | "days90" | "custom";

export interface Range {
  from: string;
  to: string;
}

/** Период для выбранного варианта. anchor — любой день внутри нужной недели или месяца. */
export function periodFor(preset: Preset, today: string, anchor: string = today, custom?: Range): Range {
  switch (preset) {
    case "today":
      return { from: today, to: today };
    case "yesterday":
      return { from: addDays(today, -1), to: addDays(today, -1) };
    case "week": {
      const monday = weekStart(anchor);
      return { from: monday, to: addDays(monday, 6) };
    }
    case "month": {
      const { first, days } = monthBounds(anchor);
      return { from: first, to: addDays(first, days - 1) };
    }
    case "days90":
      return { from: addDays(today, -89), to: today };
    case "custom":
      return custom ?? { from: today, to: today };
  }
}

/** Сдвинуть неделю или месяц на шаг назад (-1) или вперёд (1). */
export function shiftAnchor(preset: Preset, anchor: string, direction: 1 | -1): string {
  if (preset === "week") return addDays(anchor, direction * 7);
  if (preset === "month") {
    const date = new Date(`${anchor.slice(0, 7)}-01T00:00:00Z`);
    date.setUTCMonth(date.getUTCMonth() + direction);
    return date.toISOString().slice(0, 10);
  }
  return anchor;
}

/** Стрелки нужны только неделе и месяцу; вперёд дальше текущего периода не листаем. */
export function canShift(preset: Preset, anchor: string, today: string, direction: 1 | -1): boolean {
  if (preset !== "week" && preset !== "month") return false;
  if (direction === -1) return true;
  return periodFor(preset, today, anchor).from < periodFor(preset, today, today).from;
}
