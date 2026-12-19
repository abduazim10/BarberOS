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

export function Footer({ children }: { children: ReactNode }) {
  return <div className="footer">{children}</div>;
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
        <BrandMark />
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
