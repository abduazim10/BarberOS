import { useState } from "react";

import { dayOf, dayTitle, formatPrice, timeOf, timeRange, todayIn } from "../format";
import { callPhone } from "../telegram";
import type { Language } from "../types";
import { ScreenHeader } from "../ui";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { BarberAppointment } from "./types";
import { BarberStatusChip, Notice, TextArea } from "./ui";

const CHANGEABLE = new Set(["awaiting_payment", "payment_review", "confirmed"]);

interface Props {
  appointment: BarberAppointment;
  tz: string;
  lang: Language;
  onBack: () => void;
  onChanged: (appointment: BarberAppointment) => void;
  onReschedule: (appointment: BarberAppointment) => void;
  onOpenClient: (clientId: string) => void;
}

/** Детали записи и быстрые действия: пришёл / не пришёл, перенос, отмена с причиной. */
export function AppointmentScreen({ appointment, tz, lang, onBack, onChanged, onReschedule, onOpenClient }: Props) {
  const [mode, setMode] = useState<"idle" | "payment" | "cancel">("idle");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const started = new Date(appointment.start_at) <= new Date();
  const canMark = appointment.status === "confirmed" && started;
  const canChange = CHANGEABLE.has(appointment.status) && !started;

  async function run(action: () => Promise<BarberAppointment>) {
    setBusy(true);
    setError(null);
    try {
      onChanged(await action());
      setMode("idle");
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const rows: [string, string][] = [
    [bt("field_service", lang), appointment.service_name],
    [bt("field_when", lang), `${dayTitle(dayOf(appointment.start_at, tz), lang, todayIn(tz))} · ${timeRange(appointment.start_at, appointment.end_at, tz)}`],
    [bt("field_price", lang), formatPrice(appointment.price, lang)],
    [bt("field_source", lang), bt(appointment.created_by === "client" ? "source_client" : "source_barber", lang)],
  ];
  if (appointment.payment_method) rows.push([bt("field_payment", lang), bt(appointment.payment_method, lang)]);
  if (appointment.prepayment_amount) {
    const state = appointment.prepayment_refunded ? bt("refunded", lang) : appointment.prepayment_paid ? bt("prepaid", lang) : "";
    rows.push([bt("field_prepayment", lang), `${formatPrice(appointment.prepayment_amount, lang)}${state ? ` · ${state}` : ""}`]);
  }
  if (appointment.client_reply && appointment.status === "confirmed") {
    rows.push([bt("field_client_reply", lang), bt(appointment.client_reply === "coming" ? "reply_coming" : "reply_cant_come", lang)]);
  }
  const canRefund =
    (appointment.status === "cancelled" || appointment.status === "no_show") &&
    appointment.prepayment_paid &&
    !appointment.prepayment_refunded;

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={bt("appointment", lang)} onBack={onBack} />
      <div className="content">
        <button type="button" className="list-row" onClick={() => onOpenClient(appointment.client.id)}>
          <span className="list-row__main">
            <span className="list-row__title">{appointment.client.name}</span>
            <span className="list-row__sub">
              {appointment.client.phone || "—"} · {bt(appointment.client.has_telegram ? "badge_telegram" : "badge_no_telegram", lang)}
            </span>
          </span>
          <BarberStatusChip appointment={appointment} lang={lang} />
        </button>

        <div className="card rows">
          {rows.map(([label, value]) => (
            <div key={label} className="row">
              <span className="row__label">{label}</span>
              <span className="row__value">{value}</span>
            </div>
          ))}
        </div>

        {appointment.client_reply === "cant_come" && appointment.status === "confirmed" && !started && (
          <div className="notice">{bt("cant_come_notice", lang)}</div>
        )}
        {appointment.status === "cancelled" && appointment.cancel_reason && (
          <div className="hint">«{appointment.cancel_reason}»</div>
        )}
        {appointment.client.phone && (
          <button type="button" className="button button--secondary button--small" onClick={() => callPhone(appointment.client.phone)}>
            {bt("call_client", lang)}
          </button>
        )}

        {appointment.status === "awaiting_payment" && appointment.hold_expires_at && (
          <div className="notice notice--info">{bt("awaiting_until", lang, { time: timeOf(appointment.hold_expires_at, tz) })}</div>
        )}
        {appointment.status === "payment_review" && (
          <div className="card">
            <div style={{ fontWeight: 700 }}>{bt("review_title", lang)}</div>
            <div className="hint">{bt("review_hint", lang)}</div>
            <div className="actions">
              <button type="button" className="button button--small" disabled={busy} onClick={() => run(() => barberApi.decidePayment(appointment.id, true))}>
                {bt("money_arrived", lang)}
              </button>
              <button type="button" className="button button--small button--outline-danger" disabled={busy} onClick={() => run(() => barberApi.decidePayment(appointment.id, false))}>
                {bt("money_missing", lang)}
              </button>
            </div>
          </div>
        )}
        {canRefund && (
          <button type="button" className="button button--small button--secondary" disabled={busy} onClick={() => run(() => barberApi.markRefunded(appointment.id))}>
            {bt("mark_refunded", lang)}
          </button>
        )}

        {canMark && mode !== "payment" && (
          <div className="actions">
            <button type="button" className="button button--small" disabled={busy} onClick={() => setMode("payment")}>
              {bt("came", lang)}
            </button>
            <button type="button" className="button button--small button--outline-danger" disabled={busy} onClick={() => run(() => barberApi.markAttendance(appointment.id, false, ""))}>
              {bt("no_show", lang)}
            </button>
          </div>
        )}
        {canMark && mode === "payment" && (
          <div className="card">
            <div style={{ fontWeight: 700 }}>{bt("how_paid", lang)}</div>
            <div className="actions">
              <button type="button" className="button button--small" disabled={busy} onClick={() => run(() => barberApi.markAttendance(appointment.id, true, "cash"))}>
                {bt("cash", lang)}
              </button>
              <button type="button" className="button button--small" disabled={busy} onClick={() => run(() => barberApi.markAttendance(appointment.id, true, "card"))}>
                {bt("card", lang)}
              </button>
            </div>
          </div>
        )}

        {canChange && mode !== "cancel" && (
          <div className="actions">
            <button type="button" className="button button--small button--secondary" onClick={() => onReschedule(appointment)}>
              {bt("reschedule", lang)}
            </button>
            <button type="button" className="button button--small button--outline-danger" onClick={() => setMode("cancel")}>
              {bt("cancel_appointment", lang)}
            </button>
          </div>
        )}
        {canChange && mode === "cancel" && (
          <div className="card">
            <TextArea label={bt("cancel_reason", lang)} value={reason} maxLength={500} onChange={setReason} />
            {!appointment.client.has_telegram && <div className="hint">{bt("no_telegram_hint", lang)}</div>}
            <button type="button" className="button button--danger" disabled={busy || !reason.trim()} onClick={() => run(() => barberApi.cancel(appointment.id, reason.trim()))}>
              {bt("cancel_with_reason", lang)}
            </button>
            <button type="button" className="button button--secondary" onClick={() => setMode("idle")}>
              {bt("cancel_action", lang)}
            </button>
          </div>
        )}

        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
    </div>
  );
}
