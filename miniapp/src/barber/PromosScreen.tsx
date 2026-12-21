/** Скидки и промокоды мастера (D58). В шопе этот же экран открывает владелец в кабинете мастера. */

import { useState } from "react";

import { dayTitle, formatPrice, todayIn } from "../format";
import type { Language } from "../types";
import { ScreenHeader } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { DiscountKind, Promo } from "./types";
import { Field, Notice, Segmented, Toggle } from "./ui";

export function PromosScreen({ tz, lang, onBack }: { tz: string; lang: Language; onBack: () => void }) {
  const today = todayIn(tz);
  const [refresh, setRefresh] = useState(0);
  const promos = useLoad(() => barberApi.promos(), [refresh]);
  const services = useLoad(() => barberApi.services(), []);
  const [form, setForm] = useState({ title: "", code: "", kind: "percent" as DiscountKind, value: "", service: "", starts_on: "", ends_on: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      setRefresh((value) => value + 1);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const serviceName = (id: string | null) => (id ? (services.data?.find((item) => item.id === id)?.name ?? "") : bt("promo_all_services", lang));
  const describe = (promo: Promo) =>
    [
      promo.kind === "percent" ? `−${Number(promo.value)}%` : `−${formatPrice(promo.value, lang)}`,
      serviceName(promo.service),
      promo.starts_on || promo.ends_on
        ? `${promo.starts_on ? dayTitle(promo.starts_on, lang) : "…"} — ${promo.ends_on ? dayTitle(promo.ends_on, lang) : "…"}`
        : bt("promo_no_dates", lang),
    ].join(" · ");

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={bt("promos", lang)} onBack={onBack} />
      <div className="content">
        <div className="hint">{bt("promos_hint", lang)}</div>
        {promos.error && <Notice>{describeError(promos.error, lang)}</Notice>}
        {promos.data && promos.data.length === 0 && <div className="hint">{bt("no_promos", lang)}</div>}
        {promos.data?.map((promo) => (
          <div key={promo.id} className="card">
            <div className="service__head">
              <span className="service__name">
                {promo.title}
                {promo.code && <span className="tag" style={{ marginLeft: 8 }}>{promo.code}</span>}
              </span>
              <button type="button" className="pill-button" disabled={busy} onClick={() => run(() => barberApi.deletePromo(promo.id))}>
                {bt("delete", lang)}
              </button>
            </div>
            <div className="hint">{describe(promo)}</div>
            <Toggle label={bt("promo_active", lang)} checked={promo.is_active} onChange={(value) => run(() => barberApi.updatePromo(promo.id, { is_active: value }))} />
          </div>
        ))}

        <div className="card">
          <div style={{ fontWeight: 700 }}>{bt("add_promo", lang)}</div>
          <Field label={bt("promo_title", lang)} value={form.title} maxLength={128} onChange={(event) => setForm({ ...form, title: event.target.value })} />
          <Segmented
            value={form.kind}
            onChange={(kind) => setForm({ ...form, kind })}
            options={[
              { value: "percent", label: bt("promo_percent", lang) },
              { value: "fixed", label: bt("promo_fixed", lang) },
            ]}
          />
          <Field
            label={bt(form.kind === "percent" ? "promo_value_percent" : "promo_value_fixed", lang)}
            inputMode="decimal"
            value={form.value}
            onChange={(event) => setForm({ ...form, value: event.target.value.replace(/[^\d.]/g, "") })}
          />
          <label className="field">
            <span className="field__label">{bt("promo_service", lang)}</span>
            <select className="field__input" value={form.service} onChange={(event) => setForm({ ...form, service: event.target.value })}>
              <option value="">{bt("promo_all_services", lang)}</option>
              {services.data?.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name}
                </option>
              ))}
            </select>
          </label>
          <div className="row-2">
            <Field label={bt("date_from", lang)} type="date" min={today} value={form.starts_on} onChange={(event) => setForm({ ...form, starts_on: event.target.value })} />
            <Field label={bt("date_to", lang)} type="date" min={form.starts_on || today} value={form.ends_on} onChange={(event) => setForm({ ...form, ends_on: event.target.value })} />
          </div>
          <Field
            label={bt("promo_code_label", lang)}
            hint={bt("promo_code_hint", lang)}
            value={form.code}
            maxLength={32}
            autoCapitalize="characters"
            onChange={(event) => setForm({ ...form, code: event.target.value.toUpperCase() })}
          />
          {error !== null && <Notice>{describeError(error, lang)}</Notice>}
          <button
            type="button"
            className="button button--small"
            disabled={busy || !form.title.trim() || !Number(form.value)}
            onClick={() =>
              run(async () => {
                await barberApi.addPromo({
                  title: form.title.trim(),
                  code: form.code.trim(),
                  kind: form.kind,
                  value: form.value,
                  service: form.service || null,
                  starts_on: form.starts_on || null,
                  ends_on: form.ends_on || null,
                });
                setForm({ ...form, title: "", code: "", value: "" });
              })
            }
          >
            {bt("add_promo", lang)}
          </button>
        </div>
      </div>
    </div>
  );
}
