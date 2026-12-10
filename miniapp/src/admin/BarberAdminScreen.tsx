import { useEffect, useState } from "react";

import { describeError } from "../barber/errors";
import { Field, Notice, Segmented } from "../barber/ui";
import { addDays, formatPrice, todayIn } from "../format";
import type { Language } from "../types";
import { ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { adminApi, type AdminService, type PlanCode, type PrepaymentType } from "./api";
import { at } from "./texts";
import { StatusChip, formatDate } from "./ui";

interface Props {
  barberId: string;
  lang: Language;
  onBack: () => void;
  onChanged: () => void;
}

/** Карточка барбера в админке: подписка, тариф, время на оплату, предоплата услуг, экспорт. */
export function BarberAdminScreen({ barberId, lang, onBack, onChanged }: Props) {
  const [version, setVersion] = useState(0);
  const { data: barber, error: loadError } = useLoad(() => adminApi.barber(barberId), [barberId, version]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState<unknown>(null);
  const today = todayIn("Asia/Tashkent");
  const [plan, setPlan] = useState<PlanCode>("TARIFF_1");
  const [until, setUntil] = useState(addDays(today, 30));
  const [paymentWindow, setPaymentWindow] = useState("20");

  useEffect(() => {
    if (!barber) return;
    setPlan(barber.plan ?? "TARIFF_1");
    setPaymentWindow(String(barber.payment_window_min));
  }, [barber]);

  async function run(action: string, body: Record<string, unknown> = {}, note = "") {
    setBusy(true);
    setError(null);
    setMessage("");
    try {
      await adminApi.action(barberId, action, body);
      setMessage(note || at("saved", lang));
      setVersion((value) => value + 1);
      onChanged();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  if (!barber) {
    return (
      <div className="screen screen--no-footer">
        <ScreenHeader title={at("tab_barbers", lang)} onBack={onBack} />
        {loadError ? <div className="content"><Notice>{describeError(loadError, lang)}</Notice></div> : <Skeleton />}
      </div>
    );
  }

  const canActivate = barber.status === "pending_activation";
  const canResume = barber.status === "stopped" || barber.status === "pending_deletion";
  const isActive = barber.status === "active";
  const rows: [string, string][] = [
    [at("owner", lang), [barber.owner.name, barber.owner.username && `@${barber.owner.username}`].filter(Boolean).join(" · ") || "—"],
    [at("phone", lang), barber.owner.phone || "—"],
    [at("plan", lang), barber.plan ? at(`plan_${barber.plan}`, lang) : "—"],
    [at("active_until", lang), formatDate(barber.active_until)],
    [at("payment_window", lang), at("minutes", lang, { n: String(barber.payment_window_min) })],
    [at("card", lang), at(barber.has_card ? "yes" : "no", lang)],
  ];
  const planOptions = [
    { value: "TARIFF_1" as const, label: at("plan_TARIFF_1", lang) },
    { value: "TARIFF_2" as const, label: at("plan_TARIFF_2", lang) },
  ];

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={barber.display_name} subtitle={`@${barber.slug}`} onBack={onBack} />
      <div className="content">
        <StatusChip status={barber.status} lang={lang} />
        <div className="card rows">
          {rows.map(([label, value]) => (
            <div key={label} className="row">
              <span className="row__label">{label}</span>
              <span className="row__value">{value}</span>
            </div>
          ))}
        </div>

        {(canActivate || canResume) && (
          <div className="card">
            <div style={{ fontWeight: 700 }}>{at(canActivate ? "activate_title" : "resume", lang)}</div>
            {canActivate && <Segmented value={plan} onChange={setPlan} options={planOptions} />}
            <Field label={at("active_until", lang)} type="date" min={today} value={until} onChange={(event) => setUntil(event.target.value)} />
            <button
              type="button"
              className="button button--small"
              disabled={busy}
              onClick={() =>
                canActivate ? run("activate", { plan, active_until: until }) : run("resume", { active_until: until })
              }
            >
              {at(canActivate ? "activate" : "resume", lang)}
            </button>
          </div>
        )}

        {isActive && (
          <>
            <div className="card">
              <div style={{ fontWeight: 700 }}>{at("extend_title", lang)}</div>
              <div className="actions">
                <button type="button" className="button button--small" disabled={busy} onClick={() => run("extend", { months: 1 })}>
                  {at("plus_1", lang)}
                </button>
                <button type="button" className="button button--small" disabled={busy} onClick={() => run("extend", { months: 3 })}>
                  {at("plus_3", lang)}
                </button>
              </div>
              <Field label={at("until_date", lang)} type="date" min={today} value={until} onChange={(event) => setUntil(event.target.value)} />
              <button type="button" className="button button--small button--secondary" disabled={busy} onClick={() => run("extend", { until })}>
                {at("extend_to_date", lang)}
              </button>
            </div>

            <div className="card">
              <div style={{ fontWeight: 700 }}>{at("plan", lang)}</div>
              <Segmented value={plan} onChange={setPlan} options={planOptions} />
              <button type="button" className="button button--small button--secondary" disabled={busy || plan === barber.plan} onClick={() => run("plan", { plan })}>
                {at("save", lang)}
              </button>
              <Field label={`${at("payment_window", lang)}, мин`} type="number" min={5} max={1440} value={paymentWindow} onChange={(event) => setPaymentWindow(event.target.value)} />
              <button
                type="button"
                className="button button--small button--secondary"
                disabled={busy || Number(paymentWindow) === barber.payment_window_min}
                onClick={() => run("payment-window", { minutes: Number(paymentWindow) })}
              >
                {at("save", lang)}
              </button>
            </div>
          </>
        )}

        <button type="button" className="button button--small button--secondary" disabled={busy} onClick={() => run("export", {}, at("export_sent", lang))}>
          {at("export", lang)}
        </button>
        {isActive && (
          <button type="button" className="button button--small button--outline-danger" disabled={busy} onClick={() => run("stop", {}, at("confirm_in_bot", lang))}>
            {at("stop", lang)}
          </button>
        )}
        {barber.status === "pending_deletion" && (
          <button type="button" className="button button--small button--danger" disabled={busy} onClick={() => run("delete", {}, at("confirm_in_bot", lang))}>
            {at("delete", lang)}
          </button>
        )}
        {message && <Notice tone="info">{message}</Notice>}
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}

        {barber.services.length > 0 && (
          <>
            <h2 className="section-title">{at("services_title", lang)}</h2>
            {barber.services.map((service) => (
              <ServicePrepayment key={service.id} barberId={barberId} service={service} lang={lang} />
            ))}
          </>
        )}
      </div>
    </div>
  );
}

/** Правило предоплаты одной услуги (раздел 3.5, п. 1: админ может изменить правила барбера). */
function ServicePrepayment({ barberId, service, lang }: { barberId: string; service: AdminService; lang: Language }) {
  const [type, setType] = useState<PrepaymentType>(service.prepayment_type);
  const [value, setValue] = useState(service.prepayment_value ? String(Math.round(Number(service.prepayment_value))) : "");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function save() {
    setError(null);
    try {
      await adminApi.setPrepayment(barberId, service.id, type, type === "none" ? null : value || null);
      setSaved(true);
    } catch (caught) {
      setError(caught);
    }
  }

  return (
    <div className="card">
      <div className="service__head">
        <span className="service__name">{service.name}</span>
        <span className="price">{formatPrice(service.price, lang)}</span>
      </div>
      <Segmented
        value={type}
        onChange={(next) => {
          setSaved(false);
          setType(next);
        }}
        options={[
          { value: "none", label: at("prepayment_none", lang) },
          { value: "fixed", label: at("prepayment_fixed", lang) },
          { value: "percent", label: at("prepayment_percent", lang) },
        ]}
      />
      {type !== "none" && (
        <Field label={type === "fixed" ? "сум" : "%"} inputMode="numeric" value={value} onChange={(event) => {
          setSaved(false);
          setValue(event.target.value);
        }} />
      )}
      <button type="button" className="button button--small button--secondary" onClick={save}>
        {saved ? at("saved", lang) : at("save", lang)}
      </button>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}
