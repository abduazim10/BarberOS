import { useState } from "react";

import { addDays, dayNumber, dayOf, dayTitle, monthBounds, timeOf, todayIn, weekStart, weekdayShort } from "../format";
import { MONTHS_NOMINATIVE } from "../i18n";
import type { Language } from "../types";
import { Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { BarberAppointment } from "./types";
import { BarberStatusChip, Notice, Segmented } from "./ui";

type View = "day" | "week" | "month";

const ANY_MONDAY = "2026-12-14";

interface Props {
  tz: string;
  lang: Language;
  refreshKey: number;
  onOpen: (appointment: BarberAppointment) => void;
  onNew: () => void;
}

/** Календарь: день, неделя, месяц (раздел 3.9). Время — по часам барбера. */
export function CalendarTab({ tz, lang, refreshKey, onOpen, onNew }: Props) {
  const today = todayIn(tz);
  const [view, setView] = useState<View>("day");
  const [anchor, setAnchor] = useState(today);
  const [from, to] = periodOf(view, anchor);
  const { data, error, loading } = useLoad(() => barberApi.appointments(from, to), [from, to, refreshKey]);

  const step = view === "day" ? 1 : view === "week" ? 7 : 0;
  const shift = (direction: 1 | -1) =>
    setAnchor(step ? addDays(anchor, direction * step) : addMonths(anchor, direction));

  return (
    <div className="content">
      <Segmented
        value={view}
        onChange={setView}
        options={[
          { value: "day", label: bt("view_day", lang) },
          { value: "week", label: bt("view_week", lang) },
          { value: "month", label: bt("view_month", lang) },
        ]}
      />
      <div className="nav-row">
        <button type="button" className="icon-button" aria-label="‹" onClick={() => shift(-1)}>
          ‹
        </button>
        <button type="button" className="pill-button" onClick={() => setAnchor(today)}>
          {periodTitle(view, anchor, today, lang)}
        </button>
        <button type="button" className="icon-button" aria-label="›" onClick={() => shift(1)}>
          ›
        </button>
      </div>

      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && view === "day" && <DayList appointments={data} tz={tz} lang={lang} onOpen={onOpen} />}
      {data && view === "week" && <WeekList from={from} appointments={data} tz={tz} lang={lang} today={today} onOpen={onOpen} />}
      {data && view === "month" && (
        <MonthGrid
          first={from}
          appointments={data}
          tz={tz}
          lang={lang}
          today={today}
          onPickDay={(day) => {
            setAnchor(day);
            setView("day");
          }}
        />
      )}

      <button type="button" className="fab" onClick={onNew}>
        + {bt("new_appointment", lang)}
      </button>
    </div>
  );
}

function DayList({ appointments, tz, lang, onOpen }: { appointments: BarberAppointment[]; tz: string; lang: Language; onOpen: (a: BarberAppointment) => void }) {
  if (appointments.length === 0) return <div className="empty">{bt("no_appointments_day", lang)}</div>;
  return (
    <>
      {appointments.map((appointment) => (
        <AppointmentRow key={appointment.id} appointment={appointment} tz={tz} lang={lang} onOpen={onOpen} />
      ))}
    </>
  );
}

function WeekList(props: { from: string; appointments: BarberAppointment[]; tz: string; lang: Language; today: string; onOpen: (a: BarberAppointment) => void }) {
  const { from, appointments, tz, lang, today, onOpen } = props;
  return (
    <>
      {Array.from({ length: 7 }, (_, offset) => addDays(from, offset)).map((day) => {
        const items = appointments.filter((item) => dayOf(item.start_at, tz) === day);
        return (
          <section key={day} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <h2 className="section-title">{dayTitle(day, lang, today)}</h2>
            {items.length === 0 ? (
              <div className="hint">{bt("no_appointments_day", lang)}</div>
            ) : (
              items.map((item) => <AppointmentRow key={item.id} appointment={item} tz={tz} lang={lang} onOpen={onOpen} />)
            )}
          </section>
        );
      })}
    </>
  );
}

function MonthGrid(props: { first: string; appointments: BarberAppointment[]; tz: string; lang: Language; today: string; onPickDay: (day: string) => void }) {
  const { first, appointments, tz, lang, today, onPickDay } = props;
  const { days } = monthBounds(first);
  const leadingBlanks = (new Date(`${first}T00:00:00Z`).getUTCDay() + 6) % 7; // неделя с понедельника
  const counts = new Map<string, number>();
  for (const item of appointments) {
    if (item.status === "cancelled" || item.status === "expired") continue;
    const day = dayOf(item.start_at, tz);
    counts.set(day, (counts.get(day) ?? 0) + 1);
  }
  // Подписи «Пн … Вс»: берём любую неделю, начинающуюся с понедельника (14.12.2026 — понедельник).
  const mondayFirst = Array.from({ length: 7 }, (_, index) => weekdayShort(addDays(ANY_MONDAY, index), lang));
  return (
    <div className="month">
      {mondayFirst.map((name) => (
        <div key={name} className="month__head">
          {name}
        </div>
      ))}
      {Array.from({ length: leadingBlanks }, (_, index) => (
        <div key={`blank-${index}`} />
      ))}
      {Array.from({ length: days }, (_, offset) => addDays(first, offset)).map((day) => (
        <button key={day} type="button" className="month__day" aria-current={day === today ? "date" : undefined} onClick={() => onPickDay(day)}>
          {dayNumber(day)}
          <span className="month__count">{counts.get(day) ?? ""}</span>
        </button>
      ))}
    </div>
  );
}

function AppointmentRow({ appointment, tz, lang, onOpen }: { appointment: BarberAppointment; tz: string; lang: Language; onOpen: (a: BarberAppointment) => void }) {
  const faded = appointment.status === "cancelled" || appointment.status === "expired";
  return (
    <button type="button" className="list-row appointment-row" style={faded ? { opacity: 0.55 } : undefined} onClick={() => onOpen(appointment)}>
      <span className="appointment-row__time">{timeOf(appointment.start_at, tz)}</span>
      <span className="list-row__main">
        <span className="list-row__title">{appointment.client.name}</span>
        <span className="list-row__sub">{appointment.service_name}</span>
      </span>
      <BarberStatusChip appointment={appointment} lang={lang} />
    </button>
  );
}

// --- Периоды ----------------------------------------------------------------------------

/** Даты «с» и «по» (включительно) для запроса календаря. */
export function periodOf(view: View, anchor: string): [string, string] {
  if (view === "day") return [anchor, anchor];
  if (view === "week") {
    const monday = weekStart(anchor);
    return [monday, addDays(monday, 6)];
  }
  const { first, days } = monthBounds(anchor);
  return [first, addDays(first, days - 1)];
}

function addMonths(day: string, count: number): string {
  const date = new Date(`${day.slice(0, 7)}-01T00:00:00Z`);
  date.setUTCMonth(date.getUTCMonth() + count);
  return date.toISOString().slice(0, 10);
}

function periodTitle(view: View, anchor: string, today: string, lang: Language): string {
  if (view === "day") return dayTitle(anchor, lang, today);
  if (view === "week") {
    const [from, to] = periodOf("week", anchor);
    return `${dayNumber(from)} – ${dayNumber(to)} ${MONTHS_NOMINATIVE[lang][new Date(`${to}T00:00:00Z`).getUTCMonth()].toLowerCase()}`;
  }
  const date = new Date(`${anchor}T00:00:00Z`);
  return `${MONTHS_NOMINATIVE[lang][date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}
