import { useState } from "react";

import { addDays, dayNumber, dayOf, dayTitle, formatDuration, monthBounds, monthTitle, monthWeeks, timeOf, todayIn, weekStart, weekdayShort, weekdaysMondayFirst } from "../format";
import { MONTHS_GENITIVE } from "../i18n";
import { Icon } from "../icons";
import type { Theme } from "../theme";
import type { Language } from "../types";
import { Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import { layoutTimeline } from "./timeline";
import type { BarberAppointment } from "./types";
import { BarberStatusChip, isUnmarked, Notice, Segmented } from "./ui";

type View = "day" | "week" | "month";

interface Props {
  tz: string;
  lang: Language;
  theme: Theme;
  refreshKey: number;
  onOpen: (appointment: BarberAppointment) => void;
  onNew: () => void;
}

/** Отменённые и истёкшие записи не занимают время. */
const isOff = (appointment: BarberAppointment) => appointment.status === "cancelled" || appointment.status === "expired";

/** Ближайшая запись, на которую клиент ещё придёт. */
export function nextAppointment(appointments: BarberAppointment[], now: Date = new Date()): BarberAppointment | undefined {
  return appointments
    .filter((item) => item.status === "confirmed" && item.client_reply !== "cant_come" && new Date(item.end_at) > now)
    .sort((a, b) => a.start_at.localeCompare(b.start_at))[0];
}

/** Календарь: день, неделя, месяц (раздел 3.9). Время — по часам барбера. */
export function CalendarTab({ tz, lang, theme, refreshKey, onOpen, onNew }: Props) {
  const today = todayIn(tz);
  const [view, setView] = useState<View>("day");
  const [anchor, setAnchor] = useState(today);
  const [from, to] = periodOf(view, anchor);
  const { data, error, loading } = useLoad(() => barberApi.appointments(from, to), [from, to, refreshKey]);

  const step = view === "day" ? 1 : view === "week" ? 7 : 0;
  const shift = (direction: 1 | -1) =>
    setAnchor(step ? addDays(anchor, direction * step) : addMonths(anchor, direction));
  const [title, date] = view === "day" ? dayTitle(anchor, lang, today).split(", ") : [periodTitle(view, anchor, lang)];
  const isNow = from <= today && today <= to;
  const count = data && !loading ? bt("appointments_count", lang, { n: String(data.filter((item) => !isOff(item)).length) }) : "";
  const nowLabel = date ?? bt(view === "week" ? "this_week" : "this_month", lang);

  return (
    <div className="content">
      <div className="page-head">
        <div>
          <h1 className="page-title">{title}</h1>
          <div className="muted">{[isNow ? "" : date, count].filter(Boolean).join(", ") || "\u00a0"}</div>
        </div>
        <button type="button" className="new-button" onClick={onNew}>
          <Icon name="plus" />
          <span className="new-button__label">{bt("new_short", lang)}</span>
        </button>
      </div>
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
        <button type="button" className="icon-button" aria-label={bt("earlier", lang)} onClick={() => shift(-1)}>
          <Icon name="left" size={20} />
        </button>
        <button type="button" className="period" disabled={isNow} onClick={() => setAnchor(today)}>
          {isNow ? nowLabel : bt("back_to_today", lang)}
        </button>
        <button type="button" className="icon-button" aria-label={bt("later", lang)} onClick={() => shift(1)}>
          <Icon name="right" size={20} />
        </button>
      </div>
      {theme === "day" && view === "day" && (
        <div className="days days--week">
          {Array.from({ length: 7 }, (_, offset) => addDays(weekStart(anchor), offset)).map((day) => (
            <button key={day} type="button" className="day" aria-pressed={day === anchor} onClick={() => setAnchor(day)}>
              <span className="day__name">{weekdayShort(day, lang)}</span>
              <span className="day__number">{dayNumber(day)}</span>
            </button>
          ))}
        </div>
      )}

      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && view === "day" && <DayList appointments={data} tz={tz} lang={lang} theme={theme} onOpen={onOpen} />}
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
    </div>
  );
}

function DayList({ appointments, tz, lang, theme, onOpen }: { appointments: BarberAppointment[]; tz: string; lang: Language; theme: Theme; onOpen: (a: BarberAppointment) => void }) {
  if (appointments.length === 0) return <div className="empty">{bt("no_appointments_day", lang)}</div>;
  const isToday = dayOf(appointments[0].start_at, tz) === todayIn(tz);
  const next = isToday ? nextAppointment(appointments) : undefined;
  const list = (items: BarberAppointment[]) => (
    <AppointmentList appointments={items} nextId={next?.id} tz={tz} lang={lang} photos={theme === "nude"} onOpen={onOpen} />
  );

  if (theme === "dawn") {
    return (
      <>
        <DayTimeline appointments={appointments.filter((item) => !isOff(item))} nextId={next?.id} tz={tz} lang={lang} onOpen={onOpen} />
        {list(appointments.filter(isOff))}
      </>
    );
  }
  if (theme === "night" && next) {
    return (
      <>
        <button type="button" className="next-card" onClick={() => onOpen(next)}>
          <span className="next-card__note">{bt("next_client", lang)}</span>
          <span className="next-card__note">{formatDuration(next.duration_min, lang)}</span>
          <span>
            <span className="next-card__name">{next.client.name}</span>
            {next.service_name}
          </span>
          <span className="next-card__time">{timeOf(next.start_at, tz)}</span>
          <span className="next-card__open">{bt("open_appointment", lang)}</span>
        </button>
        {list(appointments.filter((item) => item !== next))}
      </>
    );
  }
  return list(appointments);
}

/** «Рассвет»: записи стоят на шкале часов, видно и свободные промежутки. */
function DayTimeline({ appointments, nextId, tz, lang, onOpen }: { appointments: BarberAppointment[]; nextId?: string; tz: string; lang: Language; onOpen: (a: BarberAppointment) => void }) {
  const layout = layoutTimeline(appointments, tz);
  if (!layout) return null;
  return (
    <div className="timeline" style={{ height: layout.height }}>
      {layout.hours.map((hour) => (
        <div key={hour.top} className="timeline__hour" style={{ top: hour.top }} aria-hidden="true">
          <span>{hour.label}</span>
        </div>
      ))}
      {appointments.map((appointment) => (
        <button
          key={appointment.id}
          type="button"
          className={appointment.id === nextId ? "visit visit--next" : "visit"}
          style={layout.blocks.get(appointment.id)}
          aria-label={`${timeOf(appointment.start_at, tz)}, ${appointment.client.name}, ${appointment.service_name}`}
          onClick={() => onOpen(appointment)}
        >
          <span className="visit__text">
            <span className="visit__name">{appointment.client.name}</span>
            <span className="visit__service">{appointment.service_name}</span>
          </span>
          <RowStatus appointment={appointment} lang={lang} />
        </button>
      ))}
    </div>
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
              <AppointmentList appointments={items} tz={tz} lang={lang} onOpen={onOpen} />
            )}
          </section>
        );
      })}
    </>
  );
}

function MonthGrid(props: { first: string; appointments: BarberAppointment[]; tz: string; lang: Language; today: string; onPickDay: (day: string) => void }) {
  const { first, appointments, tz, lang, today, onPickDay } = props;
  const counts = new Map<string, number>();
  for (const item of appointments) {
    if (isOff(item)) continue;
    const day = dayOf(item.start_at, tz);
    counts.set(day, (counts.get(day) ?? 0) + 1);
  }
  return (
    <div className="month">
      {weekdaysMondayFirst(lang).map((name) => (
        <div key={name} className="month__head">
          {name}
        </div>
      ))}
      {monthWeeks(first).map((day, cell) =>
        day === null ? (
          <span key={`blank-${cell}`} />
        ) : (
          <button key={day} type="button" className="month__day" aria-current={day === today ? "date" : undefined} onClick={() => onPickDay(day)}>
            {dayNumber(day)}
            <span className="month__count">{counts.get(day) ?? ""}</span>
          </button>
        ),
      )}
    </div>
  );
}

/** Чип статуса — только если есть что сказать: «подтверждена» видно и так. */
function RowStatus({ appointment, isNext, lang }: { appointment: BarberAppointment; isNext?: boolean; lang: Language }) {
  if (appointment.status !== "confirmed" || appointment.client_reply === "cant_come" || isUnmarked(appointment)) {
    return <BarberStatusChip appointment={appointment} lang={lang} />;
  }
  return isNext ? <span className="chip chip--awaiting_payment">{bt("next_chip", lang)}</span> : null;
}

function AppointmentList(props: { appointments: BarberAppointment[]; nextId?: string; tz: string; lang: Language; photos?: boolean; onOpen: (a: BarberAppointment) => void }) {
  const { appointments, nextId, tz, lang, photos = false, onOpen } = props;
  if (appointments.length === 0) return null;
  const withPhotos = photos && appointments.some((item) => item.service_photo);
  return (
    <div className="services appointments">
      {appointments.map((item) => {
        const classes = ["list-row appointment-row"];
        if (isOff(item)) classes.push("appointment-row--faded");
        if (item.id === nextId) classes.push("appointment-row--next");
        if (withPhotos) classes.push("appointment-row--photo");
        return (
          <button key={item.id} type="button" className={classes.join(" ")} onClick={() => onOpen(item)}>
            {withPhotos && (
              <span className="appointment-row__photo">{item.service_photo ? <img src={item.service_photo} alt="" loading="lazy" /> : <Icon name="scissors" />}</span>
            )}
            <span className="appointment-row__time">
              {timeOf(item.start_at, tz)}
              <span className="appointment-row__end">{timeOf(item.end_at, tz)}</span>
            </span>
            <span className="list-row__main">
              <span className="list-row__title">{item.client.name}</span>
              <span className="list-row__sub">{item.service_name}</span>
            </span>
            <RowStatus appointment={item} isNext={item.id === nextId} lang={lang} />
          </button>
        );
      })}
    </div>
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

function periodTitle(view: "week" | "month", anchor: string, lang: Language): string {
  if (view === "month") return monthTitle(anchor, lang);
  const [from, to] = periodOf("week", anchor);
  const month = (day: string) => MONTHS_GENITIVE[lang][Number(day.slice(5, 7)) - 1];
  return month(from) === month(to)
    ? `${dayNumber(from)}–${dayNumber(to)} ${month(to)}`
    : `${dayNumber(from)} ${month(from)} – ${dayNumber(to)} ${month(to)}`;
}
