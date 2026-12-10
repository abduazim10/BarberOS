import { useState } from "react";

import { ApiError, api } from "../api";
import {
  CANCEL_DEADLINE_HOURS,
  RESCHEDULE_DEADLINE_HOURS,
  dayOf,
  dayTitle,
  formatPrice,
  hoursUntil,
  timeOf,
  timeRange,
  todayIn,
} from "../format";
import { errorText, t } from "../i18n";
import type { Language, MyAppointment } from "../types";
import { ScreenHeader, Skeleton, StatusChip } from "../ui";
import { useLoad } from "../useLoad";

const CHANGEABLE = new Set(["awaiting_payment", "payment_review", "confirmed"]);

interface Props {
  lang: Language;
  onBack?: () => void;
  onReschedule: (appointment: MyAppointment) => void;
  onPay: (appointment: MyAppointment) => void;
}

/** «Мои записи»: предстоящие и история у всех барберов клиента. */
export function MyAppointmentsScreen({ lang, onBack, onReschedule, onPay }: Props) {
  const [tab, setTab] = useState<"upcoming" | "past">("upcoming");
  const { data, error, loading, reload } = useLoad(() => api.myAppointments(tab), [tab]);
  const [toCancel, setToCancel] = useState<MyAppointment | null>(null);
  const [actionError, setActionError] = useState<ApiError | null>(null);

  async function confirmCancel() {
    if (!toCancel) return;
    try {
      await api.cancel(toCancel.id);
      setActionError(null);
      reload();
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught : new ApiError(0, "error", ""));
    } finally {
      setToCancel(null);
    }
  }

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={t("my_appointments", lang)} onBack={onBack} />
      <div className="content">
        <div className="tabs" role="group">
          <button type="button" aria-pressed={tab === "upcoming"} onClick={() => setTab("upcoming")}>
            {t("tab_upcoming", lang)}
          </button>
          <button type="button" aria-pressed={tab === "past"} onClick={() => setTab("past")}>
            {t("tab_history", lang)}
          </button>
        </div>

        {actionError && (
          <div className="notice" role="alert">
            {errorText(actionError.code, actionError.message, lang)}
          </div>
        )}
        {loading && <Skeleton />}
        {error && <div className="notice">{errorText(error.code, error.message, lang)}</div>}
        {data && data.length === 0 && (
          <div className="empty">{t(tab === "upcoming" ? "empty_upcoming" : "empty_history", lang)}</div>
        )}
        {data?.map((appointment) => (
          <AppointmentCard
            key={appointment.id}
            appointment={appointment}
            lang={lang}
            onReschedule={() => onReschedule(appointment)}
            onCancel={() => setToCancel(appointment)}
            onPay={() => onPay(appointment)}
          />
        ))}
      </div>

      {toCancel && (
        <div className="sheet-backdrop" onClick={() => setToCancel(null)}>
          <div className="sheet" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}>
            <div className="sheet__title">{t("cancel_question", lang)}</div>
            <div className="muted">{t("cancel_effect", lang)}</div>
            <button type="button" className="button button--danger" onClick={confirmCancel}>
              {t("yes_cancel", lang)}
            </button>
            <button type="button" className="button button--secondary" onClick={() => setToCancel(null)}>
              {t("keep", lang)}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function AppointmentCard({
  appointment,
  lang,
  onReschedule,
  onCancel,
  onPay,
}: {
  appointment: MyAppointment;
  lang: Language;
  onReschedule: () => void;
  onCancel: () => void;
  onPay: () => void;
}) {
  const tz = appointment.barber.timezone;
  const hoursLeft = hoursUntil(appointment.start_at);
  const changeable = CHANGEABLE.has(appointment.status) && hoursLeft > 0;
  const beforeRescheduleDeadline = changeable && hoursLeft >= RESCHEDULE_DEADLINE_HOURS;
  const canReschedule = beforeRescheduleDeadline && appointment.can_reschedule;
  const canCancel = changeable && hoursLeft >= CANCEL_DEADLINE_HOURS;

  return (
    <div className="card">
      <div className="appointment__head">
        <span className="appointment__when">
          {dayTitle(dayOf(appointment.start_at, tz), lang, todayIn(tz))} · {timeRange(appointment.start_at, appointment.end_at, tz)}
        </span>
        <StatusChip status={appointment.status} cancelledBy={appointment.cancelled_by} lang={lang} />
      </div>
      <div className="muted">
        {appointment.service_name} · {appointment.barber.display_name} · {formatPrice(appointment.price, lang)}
      </div>
      {appointment.status === "awaiting_payment" && appointment.hold_expires_at && (
        <>
          <div className="hint">{t("awaiting_hint", lang, { time: timeOf(appointment.hold_expires_at, tz) })}</div>
          <button type="button" className="button button--small" onClick={onPay}>
            {t("pay_now", lang)} · {formatPrice(appointment.prepayment_amount ?? "0", lang)}
          </button>
        </>
      )}
      {appointment.status === "payment_review" && <div className="hint">{t("review_hint", lang)}</div>}
      {appointment.status === "cancelled" && appointment.cancel_reason && (
        <div className="hint">{t("cancel_reason", lang, { reason: appointment.cancel_reason })}</div>
      )}
      {changeable && (
        <>
          <div className="actions">
            <button
              type="button"
              className={`button button--small ${canReschedule ? "button--secondary" : "button--ghost"}`}
              disabled={!canReschedule}
              onClick={onReschedule}
            >
              {t("reschedule", lang)}
            </button>
            <button
              type="button"
              className={`button button--small ${canCancel ? "button--outline-danger" : "button--ghost"}`}
              disabled={!canCancel}
              onClick={onCancel}
            >
              {t("cancel", lang)}
            </button>
          </div>
          {/* Одна подсказка — о самой важной причине, почему кнопка неактивна. */}
          {!beforeRescheduleDeadline && <div className="hint">{t("too_late_to_change", lang)}</div>}
          {beforeRescheduleDeadline && !appointment.can_reschedule && (
            <div className="hint">{t("already_rescheduled", lang)}</div>
          )}
          {beforeRescheduleDeadline && !canCancel && <div className="hint">{t("too_late_to_cancel", lang)}</div>}
        </>
      )}
    </div>
  );
}
