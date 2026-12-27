import { useState } from "react";

import { dayNumber, monthTitle, monthWeeks, weekdaysMondayFirst } from "../format";
import { t } from "../i18n";
import { Icon } from "../icons";
import type { AvailabilityDay, Language } from "../types";

/** Выбор дня по календарю месяца (вид «Нюд»). Листать можно только месяцы, по которым есть данные. */
export function MonthPicker({ days, day, lang, onPick }: { days: AvailabilityDay[]; day: string; lang: Language; onPick: (day: string) => void }) {
  const [month, setMonth] = useState(day.slice(0, 7));
  const months = [...new Set(days.map((item) => item.date.slice(0, 7)))];
  const index = months.indexOf(month);
  const free = new Set(days.filter((item) => item.starts.length > 0).map((item) => item.date));
  return (
    <div className="card month-card">
      <div className="month-card__head">
        <h2 className="month-card__title">{monthTitle(`${month}-01`, lang)}</h2>
        <button type="button" className="icon-button" aria-label={t("previous_month", lang)} disabled={index <= 0} onClick={() => setMonth(months[index - 1])}>
          <Icon name="left" size={20} />
        </button>
        <button type="button" className="icon-button" aria-label={t("next_month", lang)} disabled={index >= months.length - 1} onClick={() => setMonth(months[index + 1])}>
          <Icon name="right" size={20} />
        </button>
      </div>
      <div className="month-card__grid">
        {weekdaysMondayFirst(lang).map((name) => (
          <span key={name} className="month__head">
            {name}
          </span>
        ))}
        {monthWeeks(`${month}-01`).map((date, cell) =>
          date === null ? (
            <span key={`blank-${cell}`} />
          ) : (
            <button key={date} type="button" className="month-card__day" disabled={!free.has(date)} aria-pressed={date === day} onClick={() => onPick(date)}>
              {dayNumber(date)}
            </button>
          ),
        )}
      </div>
    </div>
  );
}
