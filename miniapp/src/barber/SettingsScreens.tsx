/** Экраны из раздела «Ещё»: график, выходные, правила записи, отзывы. */

import { useEffect, useState } from "react";

import { dayTitle, todayIn } from "../format";
import { vibrate } from "../telegram";
import type { Language } from "../types";
import { Footer, ScreenHeader, Skeleton } from "../ui";
import { ReviewList, reviewText } from "../reviews";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { conflictingAppointments, describeError } from "./errors";
import { WEEKDAYS_MONDAY_FIRST, bt } from "./texts";
import type { BookingSettings, WorkDay } from "./types";
import { Field, Notice, Toggle } from "./ui";

// --- График ------------------------------------------------------------------------------

interface DayForm {
  works: boolean;
  start: string;
  end: string;
  hasBreak: boolean;
  breakStart: string;
  breakEnd: string;
}

const DEFAULT_DAY: DayForm = { works: false, start: "10:00", end: "20:00", hasBreak: false, breakStart: "13:00", breakEnd: "14:00" };

/** "10:00:00" → "10:00" (поле type=time работает с часами и минутами). */
const hhmm = (value: string | null) => (value ?? "").slice(0, 5);

export function toDayForms(days: WorkDay[]): DayForm[] {
  return Array.from({ length: 7 }, (_, weekday) => {
    const day = days.find((item) => item.weekday === weekday);
    if (!day) return { ...DEFAULT_DAY };
    return {
      works: true,
      start: hhmm(day.start_time),
      end: hhmm(day.end_time),
      hasBreak: Boolean(day.break_start),
      breakStart: hhmm(day.break_start) || DEFAULT_DAY.breakStart,
      breakEnd: hhmm(day.break_end) || DEFAULT_DAY.breakEnd,
    };
  });
}

export function toWorkDays(forms: DayForm[]): WorkDay[] {
  return forms.flatMap((form, weekday) =>
    form.works
      ? [{
          weekday,
          start_time: form.start,
          end_time: form.end,
          break_start: form.hasBreak ? form.breakStart : null,
          break_end: form.hasBreak ? form.breakEnd : null,
        }]
      : [],
  );
}

/** График работы. После сохранения — onSaved (кабинет возвращает на главную). */
export function ScheduleScreen({ lang, onBack, onSaved }: { lang: Language; onBack: () => void; onSaved: () => void }) {
  const { data, error: loadError } = useLoad(() => barberApi.schedule(), []);
  const [forms, setForms] = useState<DayForm[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (data) setForms(toDayForms(data.days));
  }, [data]);

  const update = (weekday: number, changes: Partial<DayForm>) => {
    setForms((current) => current && current.map((form, index) => (index === weekday ? { ...form, ...changes } : form)));
  };

  async function save() {
    if (!forms) return;
    setBusy(true);
    setError(null);
    try {
      await barberApi.saveSchedule(toWorkDays(forms));
      vibrate("success");
      onSaved();
    } catch (caught) {
      setError(caught);
      setBusy(false);
    }
  }

  return (
    <div className="screen">
      <ScreenHeader title={bt("schedule", lang)} onBack={onBack} />
      <div className="content">
        {loadError && <Notice>{describeError(loadError, lang)}</Notice>}
        {!forms && !loadError && <Skeleton />}
        {forms?.map((form, weekday) => (
          <div key={weekday} className="card">
            <Toggle label={WEEKDAYS_MONDAY_FIRST[lang][weekday]} checked={form.works} onChange={(works) => update(weekday, { works })} />
            {form.works && (
              <>
                <div className="row-2">
                  <Field label={bt("time_from", lang)} type="time" step={300} value={form.start} onChange={(event) => update(weekday, { start: event.target.value })} />
                  <Field label={bt("time_to", lang)} type="time" step={300} value={form.end} onChange={(event) => update(weekday, { end: event.target.value })} />
                </div>
                <Toggle label={bt("with_break", lang)} checked={form.hasBreak} onChange={(hasBreak) => update(weekday, { hasBreak })} />
                {form.hasBreak && (
                  <div className="row-2">
                    <Field label={bt("time_from", lang)} type="time" step={300} value={form.breakStart} onChange={(event) => update(weekday, { breakStart: event.target.value })} />
                    <Field label={bt("time_to", lang)} type="time" step={300} value={form.breakEnd} onChange={(event) => update(weekday, { breakEnd: event.target.value })} />
                  </div>
                )}
              </>
            )}
          </div>
        ))}
        <div className="hint">{bt("schedule_hint", lang)}</div>
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={!forms || busy} onClick={save}>
          {bt("save_schedule", lang)}
        </button>
      </Footer>
    </div>
  );
}

// --- Выходные и отпуска ---------------------------------------------------------------

export function TimeOffScreen({ tz, lang, onBack, onDone }: { tz: string; lang: Language; onBack: () => void; onDone: () => void }) {
  const today = todayIn(tz);
  const [refresh, setRefresh] = useState(0);
  const { data, error: loadError } = useLoad(() => barberApi.timeOff(), [refresh]);
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState(today);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      setRefresh((value) => value + 1);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const conflicts = conflictingAppointments(error);
  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={bt("time_off", lang)} onBack={onBack} />
      <div className="content">
        {loadError && <Notice>{describeError(loadError, lang)}</Notice>}
        {data && data.length === 0 && <div className="hint">{bt("no_time_off", lang)}</div>}
        {data?.map((item) => (
          <div key={item.id} className="list-row" style={{ cursor: "default" }}>
            <span className="list-row__main">
              <span className="list-row__title">
                {item.starts_on === item.ends_on ? dayTitle(item.starts_on, lang, today) : `${dayTitle(item.starts_on, lang)} — ${dayTitle(item.ends_on, lang)}`}
              </span>
              {item.note && <span className="list-row__sub">{item.note}</span>}
            </span>
            <button type="button" className="pill-button" disabled={busy} onClick={() => run(() => barberApi.deleteTimeOff(item.id))}>
              {bt("delete", lang)}
            </button>
          </div>
        ))}

        <div className="card">
          <div style={{ fontWeight: 700 }}>{bt("add_time_off", lang)}</div>
          <div className="row-2">
            <Field label={bt("date_from", lang)} type="date" min={today} value={from} onChange={(event) => {
              setFrom(event.target.value);
              if (event.target.value > to) setTo(event.target.value);
            }} />
            <Field label={bt("date_to", lang)} type="date" min={from} value={to} onChange={(event) => setTo(event.target.value)} />
          </div>
          <Field label={bt("note", lang)} value={note} maxLength={200} onChange={(event) => setNote(event.target.value)} />
          {conflicts.length > 0 ? (
            <Notice>
              {bt("conflicts_title", lang)}
              <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>
                {conflicts.map((item) => (
                  <li key={item.id}>
                    {item.start_at.slice(0, 10)} {item.start_at.slice(11, 16)} — {item.client}, {item.service}
                  </li>
                ))}
              </ul>
            </Notice>
          ) : (
            error !== null && <Notice>{describeError(error, lang)}</Notice>
          )}
          <button type="button" className="button button--small" disabled={busy || !from || !to} onClick={() => run(async () => {
            await barberApi.addTimeOff({ starts_on: from, ends_on: to, note: note.trim() });
            onDone();
          })}>
            {bt("add_time_off", lang)}
          </button>
        </div>
      </div>
    </div>
  );
}

// --- Правила записи -----------------------------------------------------------------------

const STEP_OPTIONS = [5, 10, 15, 20, 30, 45, 60];
const LEAD_OPTIONS = [0, 30, 60, 120, 180, 360, 720, 1440, 2880];

function leadLabel(minutes: number, lang: Language): string {
  if (minutes === 0) return bt("lead_none", lang);
  if (minutes < 60) return bt("minutes_short", lang, { m: String(minutes) });
  return bt("hours_short", lang, { h: String(minutes / 60) });
}

const COMEBACK_OPTIONS = [0, 2, 3, 4, 5, 6, 8, 12];

export function BookingRulesScreen({ lang, onBack, onDone }: { lang: Language; onBack: () => void; onDone: () => void }) {
  const { data, error: loadError } = useLoad(() => barberApi.bookingSettings(), []);
  const [form, setForm] = useState<BookingSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (data) setForm(data);
  }, [data]);

  async function save() {
    if (!form) return;
    setBusy(true);
    setError(null);
    try {
      await barberApi.updateBookingSettings(form);
      onDone();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const leadOptions = form && !LEAD_OPTIONS.includes(form.min_lead_min) ? [...LEAD_OPTIONS, form.min_lead_min].sort((a, b) => a - b) : LEAD_OPTIONS;
  const stepOptions = form && !STEP_OPTIONS.includes(form.slot_step_min) ? [...STEP_OPTIONS, form.slot_step_min].sort((a, b) => a - b) : STEP_OPTIONS;

  return (
    <div className="screen">
      <ScreenHeader title={bt("booking_rules", lang)} onBack={onBack} />
      <div className="content">
        {loadError && <Notice>{describeError(loadError, lang)}</Notice>}
        {!form && !loadError && <Skeleton />}
        {form && (
          <>
            <label className="field">
              <span className="field__label">{bt("slot_step", lang)}</span>
              <select className="field__input" value={form.slot_step_min} onChange={(event) => { setForm({ ...form, slot_step_min: Number(event.target.value) }); }}>
                {stepOptions.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
              <span className="hint">{bt("slot_step_hint", lang)}</span>
            </label>
            <label className="field">
              <span className="field__label">{bt("min_lead", lang)}</span>
              <select className="field__input" value={form.min_lead_min} onChange={(event) => { setForm({ ...form, min_lead_min: Number(event.target.value) }); }}>
                {leadOptions.map((value) => <option key={value} value={value}>{leadLabel(value, lang)}</option>)}
              </select>
              <span className="hint">{bt("min_lead_hint", lang)}</span>
            </label>
            <Field label={bt("max_advance", lang)} type="number" min={1} max={365} value={form.max_advance_days} onChange={(event) => { setForm({ ...form, max_advance_days: Number(event.target.value) }); }} />
            <label className="field">
              <span className="field__label">{bt("comeback", lang)}</span>
              <select className="field__input" value={form.comeback_weeks} onChange={(event) => { setForm({ ...form, comeback_weeks: Number(event.target.value) }); }}>
                {COMEBACK_OPTIONS.map((value) => <option key={value} value={value}>{value ? bt("comeback_weeks", lang, { n: String(value) }) : bt("comeback_off", lang)}</option>)}
              </select>
              <span className="hint">{bt("comeback_hint", lang)}</span>
            </label>
          </>
        )}
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={!form || busy} onClick={save}>
          {bt("save", lang)}
        </button>
      </Footer>
    </div>
  );
}

// --- Отзывы ----------------------------------------------------------------------------

export function ReviewsScreen({ tz, lang, onBack }: { tz: string; lang: Language; onBack: () => void }) {
  const { data, error } = useLoad(() => barberApi.reviews(), []);
  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={reviewText("title", lang)} onBack={onBack} />
      <div className="content">
        {error && <Notice>{describeError(error, lang)}</Notice>}
        {!data && !error && <Skeleton />}
        {data && <ReviewList data={data} tz={tz} lang={lang} showPublicHint />}
      </div>
    </div>
  );
}
