/**
 * Тонкая обёртка над window.Telegram.WebApp (скрипт telegram-web-app.js из index.html).
 * Описаны только те возможности, которые мы используем.
 */

interface TelegramBackButton {
  show(): void;
  hide(): void;
  onClick(callback: () => void): void;
  offClick(callback: () => void): void;
}

interface TelegramLocationManager {
  isInited: boolean;
  isLocationAvailable: boolean;
  isAccessRequested: boolean;
  isAccessGranted: boolean;
  init(callback: () => void): void;
  getLocation(callback: (location: { latitude: number; longitude: number } | null) => void): void;
  openSettings(): void;
}

interface TelegramWebApp {
  initData: string;
  ready(): void;
  expand(): void;
  close(): void;
  openLink(url: string): void;
  setHeaderColor(color: string): void;
  setBackgroundColor(color: string): void;
  BackButton: TelegramBackButton;
  isVersionAtLeast?(version: string): boolean;
  /** Геопозиция — с Bot API 8.0. */
  LocationManager?: TelegramLocationManager;
  HapticFeedback?: {
    notificationOccurred(type: "success" | "error" | "warning"): void;
    selectionChanged(): void;
    impactOccurred(style: "light" | "medium" | "heavy" | "rigid" | "soft"): void;
  };
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

function webApp(): TelegramWebApp | undefined {
  return window.Telegram?.WebApp;
}

/** Подписанные данные запуска. Пусто — приложение открыто не из Telegram. */
export function initData(): string {
  return webApp()?.initData ?? "";
}

/** Сообщить Telegram, что приложение готово, и развернуть его. */
export function prepareTelegramUi(): void {
  const app = webApp();
  if (!app) return;
  app.ready();
  app.expand();
}

/** Покрасить шапку Telegram и фон под приложением в цвета интерфейса (D62). */
export function setTelegramColors(header: string, background: string): void {
  try {
    webApp()?.setHeaderColor(header);
    webApp()?.setBackgroundColor(background);
  } catch {
    // Старые версии Telegram не умеют менять цвета — это не мешает работе.
  }
}

/** Показать системную кнопку «Назад» Telegram; возвращает функцию, которая её убирает. */
export function showBackButton(onBack: () => void): () => void {
  const button = webApp()?.BackButton;
  if (!button) return () => undefined;
  button.onClick(onBack);
  button.show();
  return () => {
    button.offClick(onBack);
    button.hide();
  };
}

/** Некоторые клиенты Telegram не отвечают на запрос геопозиции: ждём не дольше ms, потом — null. */
function answerWithin<T>(ms: number, ask: (done: (value: T | null) => void) => void): Promise<T | null> {
  return new Promise((resolve) => {
    window.setTimeout(() => resolve(null), ms);
    ask(resolve);
  });
}

/** Где сейчас человек: через Telegram, а в старых версиях и на компьютере — через браузер. Отказ — ошибка. */
export async function currentLocation(): Promise<{ latitude: number; longitude: number }> {
  const manager = webApp()?.isVersionAtLeast?.("8.0") ? webApp()?.LocationManager : undefined;
  if (manager) {
    if (!manager.isInited) await answerWithin<true>(3000, (done) => manager.init(() => done(true)));
    if (manager.isInited && manager.isLocationAvailable) {
      // Раньше отказали — Telegram больше не спрашивает, доступ включают в настройках бота.
      if (manager.isAccessRequested && !manager.isAccessGranted) manager.openSettings();
      const location = await answerWithin<{ latitude: number; longitude: number }>(30000, (done) => manager.getLocation(done));
      if (!location) throw new Error("location denied");
      return location;
    }
  }
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(new Error("no geolocation"));
    navigator.geolocation.getCurrentPosition(({ coords }) => resolve(coords), reject, { enableHighAccuracy: true, timeout: 15000 });
  });
}

export function openExternalLink(url: string): void {
  const app = webApp();
  if (app) app.openLink(url);
  else window.open(url, "_blank", "noopener");
}

export function closeMiniApp(): void {
  webApp()?.close();
}

export function vibrate(kind: "success" | "error"): void {
  webApp()?.HapticFeedback?.notificationOccurred(kind);
}

/** Кнопки выбора (день, время, вкладка, фильтр) — короткий «щелчок» выбора. */
const SELECTION_CONTROLS = ".day, .slot, .month__day, .month-card__day, .chip-button, .tabs button, .lang-switch button, .tabbar button";
/** Основные кнопки и строки списков — лёгкий толчок. */
const PRESS_CONTROLS = ".button, .fab, .service, .list-row, .pill-button, .place, .tile, .master";

/**
 * Тактильный отклик Telegram на нажатия — как в нативных приложениях.
 * Один общий обработчик на весь документ, чтобы не вызывать вибрацию в каждой кнопке.
 * Возвращает функцию, которая его снимает.
 */
export function enableTapHaptics(): () => void {
  function onClick(event: MouseEvent) {
    const haptics = webApp()?.HapticFeedback;
    const control = (event.target as Element | null)?.closest("button");
    if (!haptics || !control || control.disabled) return;
    try {
      if (control.matches(SELECTION_CONTROLS)) haptics.selectionChanged();
      else if (control.matches(PRESS_CONTROLS)) haptics.impactOccurred("light");
    } catch {
      // Старые версии Telegram без вибрации — просто без отклика.
    }
  }
  document.addEventListener("click", onClick);
  return () => document.removeEventListener("click", onClick);
}

/**
 * Позвонить по номеру. Внутри Telegram ссылки tel: заблокированы, поэтому открываем
 * в обычном браузере страницу call.html, а она уже запускает звонок.
 * Вне Telegram (обычный браузер) — сразу tel:.
 */
export function callPhone(phone: string): void {
  const app = webApp();
  if (app?.initData) {
    app.openLink(`${window.location.origin}${import.meta.env.BASE_URL}call.html#${encodeURIComponent(phone)}`);
  } else {
    window.location.href = `tel:${phone}`;
  }
}
