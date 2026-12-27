/**
 * Интерфейс мастера (D62): два для барберов, два для салонов красоты. Мастер выбирает его
 * в кабинете, и его же видят клиенты. Цвета и формы — в styles.css по метке data-theme на <html>.
 */

import { useLayoutEffect, useSyncExternalStore } from "react";

import { setTelegramColors } from "./telegram";

export type Theme = "night" | "day" | "dawn" | "nude";

export const BARBER_THEMES: Theme[] = ["night", "day"];
export const SALON_THEMES: Theme[] = ["dawn", "nude"];

/** Интерфейсы, из которых выбирает мастер: зависят от тарифа (D71). Первый — пока не выбрал. */
export function themesFor(isSalon: boolean): Theme[] {
  return isSalon ? SALON_THEMES : BARBER_THEMES;
}

/** Цвет шапки Telegram над приложением и фона под ним. */
const CHROME: Record<Theme, [header: string, background: string]> = {
  night: ["#121315", "#121315"],
  day: ["#f1f1ef", "#f1f1ef"],
  dawn: ["#efe6f6", "#f8e0e8"],
  nude: ["#f8f4f1", "#f8f4f1"],
};

const STORAGE_KEY = "theme";

export function asTheme(value: unknown): Theme | null {
  return typeof value === "string" && Object.hasOwn(CHROME, value) ? (value as Theme) : null;
}

const watchers = new Set<() => void>();

function watch(callback: () => void): () => void {
  watchers.add(callback);
  return () => void watchers.delete(callback);
}

export function applyTheme(theme: Theme, remember = true): void {
  document.documentElement.dataset.theme = theme;
  watchers.forEach((callback) => callback());
  setTelegramColors(...CHROME[theme]);
  if (!remember) return;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Хранилище закрыто — в следующий раз приложение на миг откроется в «Ночи».
  }
}

/** До ответа сервера: вид из ссылки бота, иначе — тот, что был в прошлый раз. */
export function startTheme(): void {
  const params = new URLSearchParams(window.location.search);
  let saved: string | null = null;
  try {
    saved = localStorage.getItem(STORAGE_KEY);
  } catch {
    // см. applyTheme
  }
  const admin = params.get("mode") === "admin"; // админка — всегда в «Ночи»
  applyTheme((admin ? null : asTheme(params.get("theme")) ?? asTheme(saved)) ?? "night", false);
}

/** Показать вид мастера, как только он известен, и перерисовать экран: от вида зависят и слова. */
export function useTheme(theme: Theme | "" | undefined): void {
  useSyncExternalStore(watch, () => document.documentElement.dataset.theme);
  useLayoutEffect(() => {
    if (theme) applyTheme(theme);
  }, [theme]);
}

/** Тексты написаны для барбершопа; в салонных видах те же слова становятся «салон» и «master» (падежи совпадают). */
export function salonWords(text: string): string {
  return text
    .replace(/(Б|б)арбершоп/g, (_, first: string) => (first === "Б" ? "Салон" : "салон"))
    .replace(/(B|b)arbershop/g, (_, first: string) => (first === "B" ? "Salon" : "salon"))
    .replace(/(B|b)arber/g, (_, first: string) => (first === "B" ? "Master" : "master"));
}

export function inThemeWords(text: string): string {
  const theme = typeof document === "undefined" ? null : asTheme(document.documentElement.dataset.theme);
  return theme && SALON_THEMES.includes(theme) ? salonWords(text) : text;
}
