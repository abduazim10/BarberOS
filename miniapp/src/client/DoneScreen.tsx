import { dayOf, dayTitle, formatPrice, timeRange, todayIn } from "../format";
import { t } from "../i18n";
import type { Language, MyAppointment } from "../types";
import { CheckIcon } from "../ui";

interface Props {
  appointment: MyAppointment;
  rescheduled: boolean;
  lang: Language;
  onMyAppointments: () => void;
  onHome: () => void;
}

export function DoneScreen({ appointment, rescheduled, lang, onMyAppointments, onHome }: Props) {
  const tz = appointment.barber.timezone;
  return (
    <div className="center">
      <div className="center__body">
        <div className="badge-circle">
          <CheckIcon />
        </div>
        <h1 className="title">{t(rescheduled ? "rescheduled" : "booked", lang)}</h1>
        <div style={{ fontSize: 16, fontWeight: 600 }}>
          {dayTitle(dayOf(appointment.start_at, tz), lang, todayIn(tz))} · {timeRange(appointment.start_at, appointment.end_at, tz)}
        </div>
        <div className="muted">
          {appointment.service_name} · {appointment.barber.display_name}
        </div>
        <div className="muted">
          {Number(appointment.discount) > 0
            ? t("price_with_discount", lang, { price: formatPrice(appointment.price, lang), discount: formatPrice(appointment.discount, lang) })
            : formatPrice(appointment.price, lang)}
        </div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <button type="button" className="button" onClick={onMyAppointments}>
          {t("my_appointments", lang)}
        </button>
        <button type="button" className="button button--secondary" onClick={onHome}>
          {t("to_home", lang)}
        </button>
      </div>
    </div>
  );
}
