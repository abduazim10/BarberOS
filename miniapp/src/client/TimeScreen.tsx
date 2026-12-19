import { useEffect, useState } from "react";

import { api } from "../api";
import { addDays, dayNumber, dayTitle, formatDuration, timeOf, todayIn, weekdayShort } from "../format";
import { errorText, t } from "../i18n";
import type { AvailabilityDay, BarberCard, Language, MyAppointment, Service } from "../types";
import { Footer, ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";

// Сколько дней показываем за раз (столько же разрешает API клиента).
const DAYS_AHEAD = 14;

/**
 * Первый день со свободным временем, если это не сегодня (D41): клиент сразу видит,
 * когда мастер свободен, а не листает занятые дни. null — сегодня есть время или свободных дней нет.
 */
export function nearestFreeDay(days: AvailabilityDay[], today: string): string | null {
  const first = days.find((item) => item.starts.length > 0)?.date ?? null;
  return first && first !== today ? first : null;
}

interface Props {
  barber: BarberCard;
  service: Service;
  reschedule?: MyAppointment;
  lang: Language;
  onBack: () => void;
  onPick: (start: string) => void;
}

/** Выбор дня и свободного времени. Время приходит от сервера — он единственный источник правды. */
export function TimeScreen({ barber, service, reschedule, lang, onBack, onPick }: Props) {
  const today = todayIn(barber.timezone);
  const { data, error, loading } = useLoad(
    () => api.availability(barber.slug, service.id, today, addDays(today, DAYS_AHEAD - 1)),
    [barber.slug, service.id, today],
  );
  const [day, setDay] = useState<string | null>(null);
  const [start, setStart] = useState<string | null>(null);

  // По умолчанию открываем первый день, где есть свободное время.
  useEffect(() => {
    if (data && day === null) setDay(data.days.find((item) => item.starts.length > 0)?.date ?? today);
  }, [data, day, today]);

  const header = (
    <ScreenHeader
      title={t(reschedule ? "reschedule_title" : "date_and_time", lang)}
      subtitle={`${service.name} · ${formatDuration(service.duration_min, lang)}`}
      onBack={onBack}
    />
  );
  if (loading) {
    return (
      <div className="screen screen--no-footer">
        {header}
        <Skeleton />
      </div>
    );
  }
  if (error || !data) {
    return (
      <div className="screen screen--no-footer">
        {header}
        <div className="content">
          <div className="notice">{errorText(error?.code ?? "error", error?.message ?? "", lang)}</div>
        </div>
      </div>
    );
  }

  const selectedDay = data.days.find((item) => item.date === day);
  const nearest = nearestFreeDay(data.days, today);
  return (
    <div className="screen">
      {header}
      <div className="content">
        {nearest && (
          <button
            type="button"
            className="notice notice--info nearest-day"
            onClick={() => {
              setDay(nearest);
              setStart(null);
            }}
          >
            {t("nearest_free_day", lang, { day: dayTitle(nearest, lang, today) })}
          </button>
        )}
        <div className="days" role="group" aria-label={t("date_and_time", lang)}>
          {data.days.map((item) => (
            <button
              key={item.date}
              type="button"
              className="day"
              disabled={item.starts.length === 0}
              aria-pressed={item.date === day}
              onClick={() => {
                setDay(item.date);
                setStart(null);
              }}
            >
              <span className="day__name">{item.date === today ? t("today", lang).slice(0, 3) : weekdayShort(item.date, lang)}</span>
              <span className="day__number">{dayNumber(item.date)}</span>
            </button>
          ))}
        </div>

        {day && <div style={{ fontSize: 15, fontWeight: 700 }}>{dayTitle(day, lang, today)}</div>}

        {selectedDay && selectedDay.starts.length > 0 ? (
          <div className="slots">
            {selectedDay.starts.map((moment) => (
              <button
                key={moment}
                type="button"
                className="slot"
                aria-pressed={moment === start}
                onClick={() => setStart(moment)}
              >
                {timeOf(moment, barber.timezone)}
              </button>
            ))}
          </div>
        ) : (
          <div className="empty">{t("no_free_time", lang)}</div>
        )}
      </div>

      <Footer>
        <button type="button" className="button" disabled={!start} onClick={() => start && onPick(start)}>
          {start ? t("next_with_time", lang, { time: timeOf(start, barber.timezone) }) : t("choose_time", lang)}
        </button>
      </Footer>
    </div>
  );
}
