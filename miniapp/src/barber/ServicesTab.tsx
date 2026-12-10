import { useState } from "react";

import { formatDuration, formatPrice } from "../format";
import type { Language } from "../types";
import { Footer, ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { BarberService } from "./types";
import { Field, Notice, Segmented, TextArea, Toggle } from "./ui";

/** Вкладка «Услуги»: список и кнопка добавления. */
export function ServicesTab({ lang, refreshKey, onOpen }: { lang: Language; refreshKey: number; onOpen: (service: BarberService | null) => void }) {
  const { data, error, loading } = useLoad(() => barberApi.services(), [refreshKey]);
  return (
    <div className="content">
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && data.length === 0 && <div className="empty">{bt("no_services", lang)}</div>}
      {data?.map((service) => (
        <button key={service.id} type="button" className="service" onClick={() => onOpen(service)}>
          <span className="service__head">
            <span className="service__name">{service.name}</span>
            <span className="price">{formatPrice(service.price, lang)}</span>
          </span>
          <span className="tags">
            <span className="tag">{formatDuration(service.duration_min, lang)}</span>
            {!service.is_active && <span className="tag">{bt("badge_hidden", lang)}</span>}
          </span>
        </button>
      ))}
      <button type="button" className="fab" onClick={() => onOpen(null)}>
        + {bt("add_service", lang)}
      </button>
    </div>
  );
}

/** Создание и редактирование услуги. Удаление — в архив: прошлые записи сохраняются. */
export function ServiceForm({
  service,
  lang,
  prepaymentAvailable,
  onBack,
  onSaved,
}: {
  service: BarberService | null;
  lang: Language;
  /** Тариф 2: можно задать предоплату (раздел 3.5). */
  prepaymentAvailable: boolean;
  onBack: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState(service?.name ?? "");
  const [description, setDescription] = useState(service?.description ?? "");
  const [price, setPrice] = useState(service ? String(Math.round(Number(service.price))) : "");
  const [duration, setDuration] = useState(String(service?.duration_min ?? 60));
  const [bufferBefore, setBufferBefore] = useState(String(service?.buffer_before_min ?? 0));
  const [bufferAfter, setBufferAfter] = useState(String(service?.buffer_after_min ?? 0));
  const [active, setActive] = useState(service?.is_active ?? true);
  const [prepaymentType, setPrepaymentType] = useState<BarberService["prepayment_type"]>(service?.prepayment_type ?? "none");
  const [prepaymentValue, setPrepaymentValue] = useState(service?.prepayment_value ? String(Math.round(Number(service.prepayment_value))) : "");
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      onSaved();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const data: Partial<BarberService> = {
    name: name.trim(),
    description: description.trim(),
    price: price.replace(/\s/g, "") || "0",
    duration_min: Number(duration),
    buffer_before_min: Number(bufferBefore) || 0,
    buffer_after_min: Number(bufferAfter) || 0,
    is_active: active,
    prepayment_type: prepaymentType,
    prepayment_value: prepaymentType === "none" ? null : prepaymentValue.replace(/\s/g, "") || null,
  };

  return (
    <div className="screen">
      <ScreenHeader title={service ? service.name : bt("add_service", lang)} onBack={onBack} />
      <div className="content">
        <Field label={bt("service_name", lang)} value={name} maxLength={128} onChange={(event) => setName(event.target.value)} />
        <TextArea label={bt("description", lang)} value={description} maxLength={1000} onChange={setDescription} />
        <div className="row-2">
          <Field label={bt("price_sum", lang)} inputMode="numeric" value={price} onChange={(event) => setPrice(event.target.value)} />
          <Field label={bt("duration_min", lang)} type="number" min={5} max={720} step={5} value={duration} onChange={(event) => setDuration(event.target.value)} />
        </div>
        <div className="row-2">
          <Field label={bt("buffer_before", lang)} type="number" min={0} max={120} step={5} value={bufferBefore} onChange={(event) => setBufferBefore(event.target.value)} />
          <Field label={bt("buffer_after", lang)} type="number" min={0} max={120} step={5} value={bufferAfter} onChange={(event) => setBufferAfter(event.target.value)} />
        </div>
        <div className="hint">{bt("buffer_hint", lang)}</div>
        <Toggle label={bt("service_active", lang)} checked={active} onChange={setActive} />
        {prepaymentAvailable && (
          <>
            <div className="field__label">{bt("prepayment_rule", lang)}</div>
            <Segmented
              value={prepaymentType}
              onChange={setPrepaymentType}
              options={[
                { value: "none", label: bt("prepayment_none", lang) },
                { value: "fixed", label: bt("prepayment_fixed", lang) },
                { value: "percent", label: bt("prepayment_percent", lang) },
              ]}
            />
            {prepaymentType !== "none" && (
              <Field
                label={bt(prepaymentType === "fixed" ? "prepayment_value_sum" : "prepayment_value_percent", lang)}
                inputMode="numeric"
                value={prepaymentValue}
                onChange={(event) => setPrepaymentValue(event.target.value)}
              />
            )}
          </>
        )}
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}

        {service && !confirmArchive && (
          <button type="button" className="button button--small button--outline-danger" onClick={() => setConfirmArchive(true)}>
            {bt("archive_service", lang)}
          </button>
        )}
        {service && confirmArchive && (
          <div className="card">
            <div>{bt("archive_confirm", lang)}</div>
            <div className="actions">
              <button type="button" className="button button--small button--danger" disabled={busy} onClick={() => run(() => barberApi.archiveService(service.id))}>
                {bt("delete", lang)}
              </button>
              <button type="button" className="button button--small button--secondary" onClick={() => setConfirmArchive(false)}>
                {bt("cancel_action", lang)}
              </button>
            </div>
          </div>
        )}
      </div>
      <Footer>
        <button
          type="button"
          className="button"
          disabled={busy || !name.trim() || !price}
          onClick={() => run(() => (service ? barberApi.updateService(service.id, data) : barberApi.createService(data)))}
        >
          {bt("save", lang)}
        </button>
      </Footer>
    </div>
  );
}
