/**
 * Направление перехода между экранами — чтобы новый экран въезжал с нужной стороны:
 * вперёд — справа, назад — слева (как в нативных приложениях).
 *
 * Сами анимации описаны в styles.css (раздел «Движение»); здесь только метка на <html>:
 * data-nav="forward" или data-nav="back". Через секунду метка снимается, и смена вкладок
 * или подгрузка данных дальше анимируются мягким появлением снизу.
 */

import { useLayoutEffect, useRef } from "react";

// Дольше самой длинной анимации появления (0,4 с + задержка до 0,25 с): данные, пришедшие
// сразу после перехода, въезжают с той же стороны, что и экран.
const LABEL_LIFETIME_MS = 900;

/** Назад — когда новый путь является началом старого: "barber/services/time" → "barber/services". */
export function isGoingBack(previousKey: string, key: string): boolean {
  return previousKey.startsWith(`${key}/`);
}

/**
 * path — названия экранов в стеке, например ["barber", "services", "time"].
 */
export function useScreenDirection(path: string[]): void {
  const key = path.join("/");
  const previousKey = useRef(key);

  // useLayoutEffect: метка ставится до отрисовки, поэтому новый экран сразу анимируется правильно.
  useLayoutEffect(() => {
    if (previousKey.current === key) return;
    const wentBack = isGoingBack(previousKey.current, key);
    previousKey.current = key;

    const root = document.documentElement;
    root.dataset.nav = wentBack ? "back" : "forward";
    window.scrollTo(0, 0); // новый экран всегда открывается с начала
    const timer = window.setTimeout(() => delete root.dataset.nav, LABEL_LIFETIME_MS);
    return () => {
      window.clearTimeout(timer);
      delete root.dataset.nav;
    };
  }, [key]);
}
