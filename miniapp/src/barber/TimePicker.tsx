import { useEffect, useState } from "react";

import { addDays, dayNumber, dayTitle, formatDuration, timeOf, todayIn, weekdayShort, zonedIso } from "../format";
import { t } from "../i18n";
import type { Language } from "../types";
import { Footer, ScreenHeader } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import { Field, Notice } from "./ui";

const DAYS_AHEAD = 14;

interface Props {
  title: string;
  subtitle: string;
  serviceId: string;
  durationMin: number;
  tz: string;
  lang: Language;
  submitLabel: string;
  onBack: () => void;
  /** Создать или перенести запись. Ошибку показывает этот же экран. */
  onSubmit: (startIso: string) => Promise<void>;
}

/**
 * Выбор времени барбером: подсказки по графику (как у клиента) или любое время вручную.
 * Сервер всё равно проверит: не в прошлом, не в выходной, не поверх другой записи.
 */
export function TimePicker({ title, subtitle, serviceId, durationMin, tz, lang, submitLabel, onBack, onSubmit }: Props) {
  const today = todayIn(tz);
  const [day, setDay] = useState(today);
  const [start, setStart] = useState<string | null>(null);
  const [manual, setManual] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // Подсказки по графику. Для архивной услуги их нет — тогда остаётся ввод вручную.
  const slots = useLoad(() => barberApi.availability(serviceId, today, addDays(today, DAYS_AHEAD - 1)), [serviceId, today]);

  useEffect(() => {
    if (manual) setStart(zonedIso(day, manual, tz));
  }, [manual, day, tz]);

  const daySlots = slots.data?.days.find((item) => item.date === day)?.starts ?? [];

  async function submit() {
    if (!start) return;
    setSending(true);
    setError(null);
    try {
      await onSubmit(start);
    } catch (caught) {
      setError(caught);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="screen">
      <ScreenHeader title={title} subtitle={`${subtitle} · ${formatDuration(durationMin, lang)}`} onBack={onBack} />
      <div className="content">
        <div className="days" role="group">
          {Array.from({ length: DAYS_AHEAD }, (_, offset) => addDays(today, offset)).map((item) => (
            <button
              key={item}
              type="button"
              className="day"
              aria-pressed={item === day}
              onClick={() => {
                setDay(item);
                setStart(null);
                setManual("");
              }}
            >
              <span className="day__name">{item === today ? t("today", lang).slice(0, 3) : weekdayShort(item, lang)}</span>
              <span className="day__number">{dayNumber(item)}</span>
            </button>
          ))}
        </div>
        <div style={{ fontSize: 15, fontWeight: 700 }}>{dayTitle(day, lang, today)}</div>

        <h2 className="section-title">{bt("free_time", lang)}</h2>
        {daySlots.length > 0 ? (
          <div className="slots">
            {daySlots.map((moment) => (
              <button
                key={moment}
                type="button"
                className="slot"
                aria-pressed={moment === start && !manual}
                onClick={() => {
                  setManual("");
                  setStart(moment);
                }}
              >
                {timeOf(moment, tz)}
              </button>
            ))}
          </div>
        ) : (
          <div className="hint">{bt("no_free_time", lang)}</div>
        )}

        <Field
          label={bt("other_time", lang)}
          type="time"
          step={300}
          value={manual}
          onChange={(event) => setManual(event.target.value)}
          hint={bt("any_time_hint", lang)}
        />
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={!start || sending} onClick={submit}>
          {start ? `${submitLabel} · ${timeOf(start, tz)}` : t("choose_time", lang)}
        </button>
      </Footer>
    </div>
  );
}
