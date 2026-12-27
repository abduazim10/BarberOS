/** Шкала дня в «Рассвете»: где стоит каждая запись и какой она высоты. */

import { timeOf } from "../format";

const MIN_BLOCK_PX = 46;
const MIN_HOUR_PX = 58;

interface Visit {
  id: string;
  start_at: string;
  duration_min: number;
}

export interface Timeline {
  hours: { label: string; top: number }[];
  blocks: Map<string, { top: number; height: number }>;
  height: number;
}

/** Масштаб растёт так, чтобы самая короткая запись осталась удобной для нажатия. null — записей нет. */
export function layoutTimeline(visits: Visit[], timeZone: string): Timeline | null {
  if (visits.length === 0) return null;
  const minutes = visits.map((visit) => {
    const [hour, minute] = timeOf(visit.start_at, timeZone).split(":").map(Number);
    return { id: visit.id, start: hour * 60 + minute, length: visit.duration_min };
  });
  const first = Math.floor(Math.min(...minutes.map((item) => item.start)) / 60);
  const last = Math.ceil(Math.max(...minutes.map((item) => item.start + item.length)) / 60);
  const hourPx = Math.max(MIN_HOUR_PX, Math.ceil((MIN_BLOCK_PX * 60) / Math.min(...minutes.map((item) => item.length))));
  const top = (minute: number) => Math.round(((minute - first * 60) / 60) * hourPx) + 10; // 10 px — половина подписи часа
  return {
    hours: Array.from({ length: last - first + 1 }, (_, index) => ({ label: `${(first + index) % 24}:00`, top: top((first + index) * 60) })),
    blocks: new Map(minutes.map((item) => [item.id, { top: top(item.start) + 2, height: top(item.start + item.length) - top(item.start) - 4 }])),
    height: top(last * 60) + 10,
  };
}
