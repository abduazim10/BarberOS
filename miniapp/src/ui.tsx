/** Общие элементы интерфейса Mini App. */

import { useEffect, type ReactNode } from "react";

import { t } from "./i18n";
import { showBackButton } from "./telegram";
import type { AppointmentStatus, Language } from "./types";

/** Заголовок экрана. Кнопку «Назад» показывает сам Telegram (системная BackButton). */
export function ScreenHeader({ title, subtitle, onBack }: { title: string; subtitle?: string; onBack?: () => void }) {
  useEffect(() => (onBack ? showBackButton(onBack) : undefined), [onBack]);
  return (
    <header className="topbar">
      <div>
        <div className="topbar__title">{title}</div>
        {subtitle && <div className="topbar__subtitle">{subtitle}</div>}
      </div>
    </header>
  );
}

/** Закреплённая снизу кнопка; summary — строка над ней: «Вторник, 29 декабря · 15:30–16:30» или итоговая сумма. */
export function Footer({ children, summary }: { children: ReactNode; summary?: { label: string; value: string; kind: "time" | "total" } }) {
  return (
    <div className={summary ? `footer footer--${summary.kind}` : "footer"}>
      {summary && (
        <div className="footer__summary">
          <span>{summary.label}</span>
          <span className="footer__value">{summary.value}</span>
        </div>
      )}
      {children}
    </div>
  );
}

/** Верх страницы мастера или салона: фото, язык и кнопка справа. Без фото остаётся только строка кнопок. */
export function Hero({ photo, name, lang, onLanguage, children }: { photo?: string | null; name: string; lang: Language; onLanguage: (lang: Language) => void; children?: ReactNode }) {
  const other = lang === "ru" ? "uz" : "ru";
  return (
    <div className={photo ? "hero" : "hero hero--empty"}>
      {photo && <img className="hero__photo" src={photo} alt={name} />}
      <div className="hero__bar">
        <button type="button" className="hero-button" aria-label={other === "uz" ? "O‘zbekcha" : "Русский"} onClick={() => onLanguage(other)}>
          {lang.toUpperCase()}
        </button>
        {children}
      </div>
    </div>
  );
}

/** Средняя оценка одной строкой: звезда, число и подпись. */
export function Rating({ value, children }: { value: string; children?: ReactNode }) {
  return (
    <span className="rating">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path d="M12 2.5l2.9 5.9 6.6.9-4.8 4.6 1.2 6.5L12 17.3l-5.9 3.1 1.2-6.5L2.5 9.3l6.6-.9Z" />
      </svg>
      {value}
      {children && <span className="rating__note">{children}</span>}
    </span>
  );
}

/**
 * Заглушка на время загрузки: мерцающие блоки на месте будущих карточек.
 * Выглядит живее спиннера и не «прыгает», когда приходят данные.
 */
export function Skeleton() {
  return (
    <div className="skeleton" role="status" aria-live="polite" aria-label="Загрузка / Yuklanmoqda">
      <div className="skeleton__block skeleton__block--tall" />
      <div className="skeleton__block" />
      <div className="skeleton__block" />
      <div className="skeleton__block" />
    </div>
  );
}

export function Message({ title, text, action }: { title?: string; text: string; action?: ReactNode }) {
  return (
    <div className="center">
      <div className="center__body">
        {title && <h1 className="title">{title}</h1>}
        <p className="muted">{text}</p>
      </div>
      {action}
    </div>
  );
}

export function StatusChip({
  status,
  cancelledBy,
  lang,
}: {
  status: AppointmentStatus;
  cancelledBy: string;
  lang: Language;
}) {
  let label = t(`status_${status}`, lang);
  if (status === "cancelled" && cancelledBy === "barber") label = t("status_cancelled_by_barber", lang);
  if (status === "cancelled" && cancelledBy === "client") label = t("status_cancelled_by_client", lang);
  return <span className={`chip chip--${status}`}>{label}</span>;
}

export function LanguageSwitch({ lang, onChange }: { lang: Language; onChange: (lang: Language) => void }) {
  return (
    <div className="lang-switch" role="group" aria-label="Язык / Til">
      {(["ru", "uz"] as const).map((code) => (
        <button key={code} type="button" aria-pressed={lang === code} onClick={() => onChange(code)}>
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

export function CheckIcon() {
  return (
    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

/** Знак BarberOS — барберский столб (D43). Та же геометрия, что в design/logo/barberos-mark.svg. */
export function PoleIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <g fill="currentColor">
        <rect x="24" y="8" width="52" height="8" rx="4" />
        <rect x="24" y="84" width="52" height="8" rx="4" />
      </g>
      <rect x="31" y="21" width="38" height="58" rx="7" fill="none" stroke="currentColor" strokeWidth="5" />
      <svg x="33.5" y="23.5" width="33" height="53" viewBox="33.5 23.5 33 53" overflow="hidden">
        <g stroke="currentColor" strokeWidth="7">
          {[30, 47, 64, 81, 98, 115].map((offset) => (
            <path key={offset} d={`M20 ${offset} L80 ${offset - 40}`} />
          ))}
        </g>
      </svg>
    </svg>
  );
}

/** Знак в плашке — для шапок экранов. */
export function BrandMark() {
  return (
    <div className="brand__mark" aria-hidden="true">
      <PoleIcon />
    </div>
  );
}
