import { useEffect, useState } from "react";

import { ApiError, api } from "../api";
import { dayOf, dayTitle, formatPrice, timeOf, timeRange, todayIn } from "../format";
import { errorText, t } from "../i18n";
import { closeMiniApp } from "../telegram";
import type { Language, MyAppointment } from "../types";
import { Footer, ScreenHeader } from "../ui";

interface Props {
  appointment: MyAppointment;
  lang: Language;
  onBack?: () => void;
}

/** «16 цифр» → «8600 1234 5678 9012» — так номер проще сверить и перепечатать. */
export function groupCard(number: string): string {
  return number.replace(/(\d{4})(?=\d)/g, "$1 ");
}

/**
 * Реквизиты предоплаты (раздел 3.5): сумма, карта, получатель, срок.
 * «Я оплатил» → бот ждёт чек в чате; статус сменится, когда чек придёт (D21).
 */
export function PayScreen({ appointment, lang, onBack }: Props) {
  const tz = appointment.barber.timezone;
  const [claimed, setClaimed] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [now, setNow] = useState(() => Date.now());

  // Раз в 15 секунд обновляем экран, чтобы истёкшую бронь не пытались оплатить.
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 15_000);
    return () => window.clearInterval(timer);
  }, []);
  const expired = appointment.hold_expires_at !== null && new Date(appointment.hold_expires_at).getTime() <= now;
  const payment = appointment.payment;

  async function claim() {
    setError(null);
    try {
      await api.claimPayment(appointment.id);
      setClaimed(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, "error", ""));
    }
  }

  const rows: [string, string][] = [
    [t("pay_amount", lang), formatPrice(appointment.prepayment_amount ?? "0", lang)],
    [t("field_service", lang), appointment.service_name],
    [t("field_date", lang), `${dayTitle(dayOf(appointment.start_at, tz), lang, todayIn(tz))} · ${timeRange(appointment.start_at, appointment.end_at, tz)}`],
    [t("field_master", lang), appointment.barber.display_name],
  ];

  return (
    <div className="screen">
      <ScreenHeader title={t("pay_title", lang)} onBack={onBack} />
      <div className="content">
        <div className="card rows">
          {rows.map(([label, value]) => (
            <div key={label} className="row">
              <span className="row__label">{label}</span>
              <span className="row__value">{value}</span>
            </div>
          ))}
        </div>

        {payment && (
          <div className="card">
            <div className="row__label">{t("pay_card", lang)}</div>
            <div className="link-box" style={{ fontSize: 20, letterSpacing: "0.06em", fontWeight: 700 }}>
              {groupCard(payment.card_number)}
            </div>
            <div className="muted">
              {t("pay_holder", lang)}: <b>{payment.card_holder}</b>
            </div>
            <button
              type="button"
              className="button button--small button--secondary"
              onClick={() => navigator.clipboard.writeText(payment.card_number).then(() => setCopied(true), () => setCopied(false))}
            >
              {copied ? t("card_copied", lang) : t("copy_card", lang)}
            </button>
          </div>
        )}

        {appointment.hold_expires_at && !expired && (
          <div className="notice notice--info">{t("pay_until", lang, { time: timeOf(appointment.hold_expires_at, tz) })}</div>
        )}
        {expired && <div className="notice">{t("error_hold_expired", lang)}</div>}
        {claimed && <div className="notice notice--info">{t("send_receipt_in_chat", lang)}</div>}
        {error && (
          <div className="notice" role="alert">
            {errorText(error.code, error.message, lang)}
          </div>
        )}
      </div>
      <Footer>
        {claimed ? (
          <button type="button" className="button" onClick={closeMiniApp}>
            {t("go_to_chat", lang)}
          </button>
        ) : (
          <button type="button" className="button" disabled={expired} onClick={claim}>
            {t("i_paid", lang)}
          </button>
        )}
      </Footer>
    </div>
  );
}
