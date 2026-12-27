/** Общие элементы кабинета барбера. */

import type { InputHTMLAttributes, ReactNode } from "react";

import type { Language } from "../types";
import { bt } from "./texts";
import type { BarberAppointment } from "./types";

export type Tab = "calendar" | "clients" | "finance" | "services" | "more";

const TABS: { tab: Tab; label: "tab_calendar" | "tab_clients" | "tab_finance" | "tab_services" | "tab_more"; icon: string }[] = [
  { tab: "calendar", label: "tab_calendar", icon: "M7 3v3M17 3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z" },
  { tab: "clients", label: "tab_clients", icon: "M16 19v-1a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v1M10 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM20 19v-1a4 4 0 0 0-3-3.9M15 4.1a3 3 0 0 1 0 5.8" },
  { tab: "finance", label: "tab_finance", icon: "M4 7h16v12H4zM4 7l2-3h12l2 3M16 13h.01" },
  { tab: "services", label: "tab_services", icon: "M9 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM20 4 8.12 15.88M14.47 14.48 20 20M8.12 8.12 12 12" },
  { tab: "more", label: "tab_more", icon: "M5 12h.01M12 12h.01M19 12h.01" },
];

/** Нижнее меню кабинета. */
export function TabBar({ active, lang, onChange, only }: { active: Tab; lang: Language; onChange: (tab: Tab) => void; only?: Tab[] }) {
  return (
    <nav className="tabbar" aria-label="Кабинет">
      {TABS.filter(({ tab }) => !only || only.includes(tab)).map(({ tab, label, icon }) => (
        <button key={tab} type="button" aria-current={tab === active ? "page" : undefined} onClick={() => onChange(tab)}>
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={tab === "more" ? 3 : 1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d={icon} />
          </svg>
          <span>{bt(label, lang)}</span>
        </button>
      ))}
    </nav>
  );
}

/** Поле ввода с подписью и подсказкой. */
export function Field({
  label,
  hint,
  error,
  ...input
}: { label: string; hint?: string; error?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      <input className="field__input" {...input} />
      {error ? <span className="field__error">{error}</span> : hint && <span className="hint">{hint}</span>}
    </label>
  );
}

export function TextArea({
  label,
  value,
  onChange,
  maxLength,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  maxLength?: number;
}) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      <textarea className="field__input field__input--area" value={value} maxLength={maxLength} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

export function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (value: boolean) => void }) {
  return (
    <label className="toggle">
      <span>{label}</span>
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      <span className="toggle__track" aria-hidden="true" />
    </label>
  );
}

/** Переключатель из нескольких вариантов (День / Неделя / Месяц). */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="tabs" role="group" style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
      {options.map((option) => (
        <button key={option.value} type="button" aria-pressed={option.value === value} onClick={() => onChange(option.value)}>
          {option.label}
        </button>
      ))}
    </div>
  );
}

export function Notice({ children, tone = "error" }: { children: ReactNode; tone?: "error" | "info" }) {
  return (
    <div className={tone === "info" ? "notice notice--info" : "notice"} role={tone === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

/** Кнопка выбора фото с телефона. */
export function PhotoButton({ label, disabled, onPick }: { label: string; disabled?: boolean; onPick: (file: File) => void }) {
  return (
    <label className="button button--small button--secondary">
      {label}
      <input
        type="file"
        accept="image/jpeg,image/png,image/webp"
        hidden
        disabled={disabled}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) onPick(file);
        }}
      />
    </label>
  );
}

/** Одно фото: показать, заменить или убрать. */
export function PhotoField({ label, hint, url, disabled, lang, onPick, onRemove }: { label: string; hint?: string; url: string | null; disabled?: boolean; lang: Language; onPick: (file: File) => void; onRemove: () => void }) {
  return (
    <div className="field">
      <span className="field__label">{label}</span>
      <div className="photo-field">
        {url && <img className="photo-field__image" src={url} alt="" />}
        <div className="photo-field__actions">
          <PhotoButton label={bt(url ? "replace_photo" : "add_photo", lang)} disabled={disabled} onPick={onPick} />
          {url && (
            <button type="button" className="button button--small button--outline-danger" disabled={disabled} onClick={onRemove}>
              {bt("delete", lang)}
            </button>
          )}
        </div>
      </div>
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

/** Запись уже закончилась, а барбер ещё не отметил, пришёл ли клиент. */
export function isUnmarked(appointment: BarberAppointment, now: Date = new Date()): boolean {
  return appointment.status === "confirmed" && new Date(appointment.end_at) <= now;
}

/** Статус записи глазами барбера («Отменил клиент», «Не отмечено» и т. д.). */
export function BarberStatusChip({ appointment, lang }: { appointment: BarberAppointment; lang: Language }) {
  if (isUnmarked(appointment)) return <span className="chip chip--awaiting_payment">{bt("unmarked", lang)}</span>;
  // Клиент ответил «Не смогу» на напоминание за сутки (D37) — барберу важнее всего это.
  if (appointment.status === "confirmed" && appointment.client_reply === "cant_come") {
    return <span className="chip chip--cancelled">{bt("chip_cant_come", lang)}</span>;
  }
  const labels: Record<string, string> = {
    confirmed: lang === "uz" ? "Tasdiqlangan" : "Подтверждена",
    completed: lang === "uz" ? "Yakunlangan" : "Завершена",
    no_show: lang === "uz" ? "Kelmadi" : "Неявка",
    awaiting_payment: lang === "uz" ? "To‘lov kutilmoqda" : "Ожидает оплаты",
    payment_review: lang === "uz" ? "To‘lov tekshirilmoqda" : "Проверка оплаты",
    expired: lang === "uz" ? "Muddati o‘tgan" : "Истекла",
    cancelled:
      appointment.cancelled_by === "client" ? bt("status_cancelled_by_client", lang) : bt("status_cancelled_by_you", lang),
  };
  return <span className={`chip chip--${appointment.status}`}>{labels[appointment.status]}</span>;
}
