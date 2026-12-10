import type { Language } from "../types";
import type { BarberStatus } from "./api";
import { at } from "./texts";

const STATUS_CLASS: Record<BarberStatus, string> = {
  pending_activation: "chip chip--awaiting_payment",
  active: "chip chip--confirmed",
  stopped: "chip chip--cancelled",
  pending_deletion: "chip chip--expired",
};

export function StatusChip({ status, lang }: { status: BarberStatus; lang: Language }) {
  return <span className={STATUS_CLASS[status]} style={{ alignSelf: "flex-start" }}>{at(`status_${status}`, lang)}</span>;
}

/** «15.01.2027» по Ташкенту или «—». */
export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("ru-RU", { timeZone: "Asia/Tashkent", day: "2-digit", month: "2-digit", year: "numeric" }).format(
    new Date(iso),
  );
}

/** Сколько полных дней осталось до даты (отрицательное — срок прошёл). */
export function daysLeft(iso: string, now: Date = new Date()): number {
  return Math.floor((new Date(iso).getTime() - now.getTime()) / 86_400_000);
}
