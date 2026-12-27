import { useMemo, useState } from "react";

import { ApiError, api, newIdempotencyKey } from "../api";
import { dayOf, dayTitle, endOf, formatDuration, formatPrice, timeRange, todayIn } from "../format";
import { errorText, t } from "../i18n";
import { Icon, type IconName } from "../icons";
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

  // «День» и «Нюд» показывают крупно услугу, «Ночь» и «Рассвет» — мастера.
  const serviceFirst = barber.theme === "day" || barber.theme === "nude";
  const cover = (serviceFirst && "photo" in service && service.photo) || barber.photos[0];
  const duration = formatDuration(service.duration_min, lang);
  const price = formatPrice(service.price, lang);
  const rows: [IconName, string, string][] = [
    serviceFirst ? ["user", t("field_master", lang), barber.display_name] : ["scissors", t("field_service", lang), service.name],
    ["calendar", t("field_date", lang), dayTitle(dayOf(start, tz), lang, todayIn(tz))],
    ["clock", t("field_time", lang), timeRange(start, endOf(start, service.duration_min), tz)],
  ];
  if (barber.address) rows.push(["pin", t("field_address", lang), barber.address]);
  // При переносе предоплата остаётся за записью — показываем её только для новой записи.
  const prepayment = reschedule ? null : service.prepayment_amount;
  if (prepayment) rows.push(["wallet", t("prepayment", lang), formatPrice(prepayment, lang)]);

  return (
    <div className="screen">
      <ScreenHeader title={t("check_booking", lang)} onBack={onBack} />
      <div className="content">
        <div className="booking">
          <div className="booking__head">
            {cover && <img src={cover} alt="" />}
            <div className="booking__title">
              <div className="booking__name">{serviceFirst ? service.name : barber.display_name}</div>
              <div className="booking__sub">{duration}</div>
            </div>
          </div>
          {rows.map(([icon, label, value]) => (
            <div key={label} className="row">
              <span className="row__icon">
                <Icon name={icon} size={20} />
              </span>
              <span className="row__label">{label}</span>
              <span className="row__value">{value}</span>
            </div>
          ))}
        </div>
        {prepayment && <div className="notice notice--info">{t("prepayment_hint", lang)}</div>}
        {!reschedule && (
          <label className="promo">
            <Icon name="tag" size={20} />
            <input
              placeholder={t("promo_code", lang)}
              aria-label={t("promo_code", lang)}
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
      <Footer summary={{ kind: "total", label: t(prepayment ? "field_price" : "pay_on_site", lang), value: price }}>
        {error?.code === "slot_unavailable" ? (
          <button type="button" className="button" onClick={onBack}>
            {t("choose_time", lang)}
          </button>
        ) : (
          <button type="button" className="button" disabled={sending} onClick={submit}>
            {sending ? t("loading", lang) : t(reschedule ? "confirm_reschedule" : "book", lang)}
            {!sending && <span className="button__aside">{price}</span>}
          </button>
        )}
      </Footer>
    </div>
  );
}
