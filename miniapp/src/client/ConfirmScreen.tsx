import { useMemo, useState } from "react";

import { ApiError, api, newIdempotencyKey } from "../api";
import { dayOf, dayTitle, formatPrice, timeOf, todayIn } from "../format";
import { errorText, t } from "../i18n";
import { vibrate } from "../telegram";
import type { BarberCard, Language, MyAppointment, Service } from "../types";
import { Footer, ScreenHeader } from "../ui";

interface Props {
  barber: BarberCard;
  service: Service;
  start: string;
  reschedule?: MyAppointment;
  lang: Language;
  onBack: () => void;
  onDone: (appointment: MyAppointment) => void;
}

function endOf(start: string, durationMin: number): string {
  return new Date(new Date(start).getTime() + durationMin * 60_000).toISOString();
}

export function ConfirmScreen({ barber, service, start, reschedule, lang, onBack, onDone }: Props) {
  // Один ключ на этот экран: повторное нажатие или повтор запроса не создаст вторую запись.
  const idempotencyKey = useMemo(newIdempotencyKey, []);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [promoCode, setPromoCode] = useState("");
  const tz = barber.timezone;

  async function submit() {
    setSending(true);
    setError(null);
    try {
      const appointment = reschedule
        ? await api.reschedule(reschedule.id, start)
        : await api.book(barber.slug, service.id, start, idempotencyKey, promoCode);
      vibrate("success");
      onDone(appointment);
    } catch (caught) {
      vibrate("error");
      setError(caught instanceof ApiError ? caught : new ApiError(0, "error", ""));
    } finally {
      setSending(false);
    }
  }

  const rows: [string, string][] = [
    [t("field_master", lang), barber.display_name],
    [t("field_service", lang), service.name],
    [t("field_date", lang), dayTitle(dayOf(start, tz), lang, todayIn(tz))],
    [t("field_time", lang), `${timeOf(start, tz)}–${timeOf(endOf(start, service.duration_min), tz)}`],
    [t("field_price", lang), formatPrice(service.price, lang)],
  ];
  // При переносе предоплата остаётся за записью — показываем её только для новой записи.
  const prepayment = reschedule ? null : service.prepayment_amount;
  if (prepayment) rows.push([t("prepayment", lang), formatPrice(prepayment, lang)]);

  return (
    <div className="screen">
      <ScreenHeader title={t("check_booking", lang)} onBack={onBack} />
      <div className="content">
        <div className="card rows">
          {rows.map(([label, value]) => (
            <div key={label} className="row">
              <span className="row__label">{label}</span>
              <span className="row__value">{value}</span>
            </div>
          ))}
        </div>
        {prepayment && <div className="notice notice--info">{t("prepayment_hint", lang)}</div>}
        {!reschedule && (
          <label className="field">
            <span className="field__label">{t("promo_code", lang)}</span>
            <input
              className="field__input"
              value={promoCode}
              maxLength={32}
              autoCapitalize="characters"
              onChange={(event) => {
                setPromoCode(event.target.value);
                if (error?.code.startsWith("promo_")) setError(null);
              }}
            />
          </label>
        )}
        {!reschedule && (service.sale_price || promoCode) && <p className="hint">{t("discount_hint", lang)}</p>}
        <p className="hint">{t("rules_hint", lang)}</p>
        {error && (
          <div className="notice" role="alert">
            {errorText(error.code, error.message, lang)}
          </div>
        )}
      </div>
      <Footer>
        {error?.code === "slot_unavailable" ? (
          <button type="button" className="button" onClick={onBack}>
            {t("choose_time", lang)}
          </button>
        ) : (
          <button type="button" className="button" disabled={sending} onClick={submit}>
            {sending ? t("loading", lang) : t(reschedule ? "confirm_reschedule" : "book", lang)}
          </button>
        )}
      </Footer>
    </div>
  );
}
