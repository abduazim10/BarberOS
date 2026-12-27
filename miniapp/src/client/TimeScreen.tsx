import { useEffect, useState } from "react";

import { api } from "../api";
import { addDays, dayNumber, dayTitle, endOf, formatDuration, formatPrice, partsOfDay, timeOf, timeRange, todayIn, weekdayShort } from "../format";
import { errorText, t } from "../i18n";
import type { AvailabilityDay, BarberCard, Language, MyAppointment, Service } from "../types";
import { Footer, ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { MonthPicker } from "./MonthPicker";

// Сколько дней показываем: лента на две недели, а в «Нюд» — календарь на месяц (больше API клиента не отдаёт).
const STRIP_DAYS = 14;
const CALENDAR_DAYS = 31;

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
  const calendar = barber.theme === "nude";
  const daysAhead = calendar ? CALENDAR_DAYS : STRIP_DAYS;
  const { data, error, loading } = useLoad(
    () => api.availability(barber.slug, service.id, today, addDays(today, daysAhead - 1)),
    [barber.slug, service.id, today, daysAhead],
  );
  const [day, setDay] = useState<string | null>(null);
  const [start, setStart] = useState<string | null>(null);

  // По умолчанию открываем первый день, где есть свободное время.
  useEffect(() => {
    if (data && day === null) setDay(data.days.find((item) => item.starts.length > 0)?.date ?? today);
  }, [data, day, today]);

  const cover = barber.theme === "night" ? (barber.photos[1] ?? barber.photos[0]) : undefined;
  const facts = `${formatPrice(service.price, lang)}, ${formatDuration(service.duration_min, lang)}`;
  const header = (
    <>
      {cover && <img className="cover" src={cover} alt="" />}
      <ScreenHeader
        title={t(reschedule ? "reschedule_title" : "date_and_time", lang)}
        subtitle={barber.theme === "day" ? undefined : `${service.name}, ${formatDuration(service.duration_min, lang)}`}
        onBack={onBack}
      />
      {barber.theme === "day" && (
        <div className="picked-service">
          {"photo" in service && service.photo && <img src={service.photo} alt="" />}
          <span>
            <span className="service__name">{service.name}</span>
            <span className="muted">{facts}</span>
          </span>
        </div>
      )}
    </>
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
  const pickDay = (date: string) => {
    setDay(date);
    setStart(null);
  };
  return (
    <div className="screen">
      {header}
      <div className="content">
        {nearest && nearest !== day && (
          <button
            type="button"
            className="notice notice--info nearest-day"
            onClick={() => pickDay(nearest)}
          >
            {t("nearest_free_day", lang, { day: dayTitle(nearest, lang, today) })}
          </button>
        )}
        {calendar && day && <MonthPicker key={nearest === day ? "nearest" : "month"} days={data.days} day={day} lang={lang} onPick={pickDay} />}
        {!calendar && <div className="days" role="group" aria-label={t("date_and_time", lang)}>
          {data.days.map((item) => (
            <button
              key={item.date}
              type="button"
              className="day"
              disabled={item.starts.length === 0}
              aria-pressed={item.date === day}
              onClick={() => pickDay(item.date)}
            >
              <span className="day__name">{item.date === today ? t("today", lang).slice(0, 3) : weekdayShort(item.date, lang)}</span>
              <span className="day__number">{dayNumber(item.date)}</span>
            </button>
          ))}
        </div>}

        {day && <div className="day-title">{dayTitle(day, lang, today)}</div>}

        {selectedDay && selectedDay.starts.length > 0 ? (
          <div className="slot-groups">
            {partsOfDay(selectedDay.starts, barber.timezone).map(({ part, starts }) => (
              <section key={part}>
                <h2 className="slot-groups__title">{t(part, lang)}</h2>
                <div className="slots">
                  {starts.map((moment) => (
                    <button key={moment} type="button" className="slot" aria-pressed={moment === start} onClick={() => setStart(moment)}>
                      {timeOf(moment, barber.timezone)}
                    </button>
                  ))}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <div className="empty">{t("no_free_time", lang)}</div>
        )}
      </div>

      <Footer
        summary={
          start && day
            ? { kind: "time", label: dayTitle(day, lang, today), value: timeRange(start, endOf(start, service.duration_min), barber.timezone) }
            : undefined
        }
      >
        <button type="button" className="button" disabled={!start} onClick={() => start && onPick(start)}>
          {t(start ? "next" : "choose_time", lang)}
          {start && <span className="button__aside">{timeOf(start, barber.timezone)}</span>}
        </button>
      </Footer>
    </div>
  );
}
