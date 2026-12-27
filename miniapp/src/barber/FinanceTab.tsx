/**
 * Вкладка «Финансы» (раздел 5): деньги, метрики и операции за период.
 * Все цифры считает сервер (apps/finance/analytics.py); здесь только показываем.
 */

import { useState } from "react";

import { dayNumber, dayOf, dayTitle, formatPrice, timeOf, todayIn } from "../format";
import { MONTHS_NOMINATIVE } from "../i18n";
import type { Language } from "../types";
import { Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { canShift, periodFor, shiftAnchor, type Preset, type Range } from "./periods";
import { bt, type BarberTextKey } from "./texts";
import type { Analytics, LinkStats, Operation } from "./types";
import { Field, Notice } from "./ui";

const PRESETS: { value: Preset; label: BarberTextKey }[] = [
  { value: "today", label: "period_today" },
  { value: "yesterday", label: "period_yesterday" },
  { value: "week", label: "period_week" },
  { value: "month", label: "period_month" },
  { value: "days90", label: "period_90" },
  { value: "custom", label: "period_custom" },
];

interface Props {
  tz: string;
  lang: Language;
  refreshKey: number;
  onAddExpense: () => void;
}

export function FinanceTab({ tz, lang, refreshKey, onAddExpense }: Props) {
  const today = todayIn(tz);
  const [preset, setPreset] = useState<Preset>("month");
  const [anchor, setAnchor] = useState(today);
  const [custom, setCustom] = useState<Range>({ from: today, to: today });
  const [deletedVersion, setDeletedVersion] = useState(0);
  const range = periodFor(preset, today, anchor, custom);
  const validRange = range.from <= range.to;

  const analytics = useLoad(
    () => (validRange ? barberApi.analytics(range.from, range.to) : Promise.resolve(null)),
    [range.from, range.to, refreshKey, deletedVersion],
  );
  const operations = useLoad(
    () => (validRange ? barberApi.operations(range.from, range.to) : Promise.resolve([])),
    [range.from, range.to, refreshKey, deletedVersion],
  );

  return (
    <div className="content">
      <div className="chips" role="group">
        {PRESETS.map((item) => (
          <button
            key={item.value}
            type="button"
            className="chip-button"
            aria-pressed={preset === item.value}
            onClick={() => {
              setPreset(item.value);
              setAnchor(today);
            }}
          >
            {bt(item.label, lang)}
          </button>
        ))}
      </div>

      {(preset === "week" || preset === "month") && (
        <div className="nav-row">
          <button type="button" className="icon-button" aria-label="‹" onClick={() => setAnchor(shiftAnchor(preset, anchor, -1))}>
            ‹
          </button>
          <div className="nav-row__title">{rangeTitle(preset, range, lang)}</div>
          <button
            type="button"
            className="icon-button"
            aria-label="›"
            disabled={!canShift(preset, anchor, today, 1)}
            onClick={() => setAnchor(shiftAnchor(preset, anchor, 1))}
          >
            ›
          </button>
        </div>
      )}
      {preset === "custom" && (
        <div className="row-2">
          <Field label={bt("date_from", lang)} type="date" value={custom.from} max={today} onChange={(event) => setCustom({ ...custom, from: event.target.value })} />
          <Field label={bt("date_to", lang)} type="date" value={custom.to} min={custom.from} onChange={(event) => setCustom({ ...custom, to: event.target.value })} />
        </div>
      )}

      {analytics.error && <Notice>{describeError(analytics.error, lang)}</Notice>}
      {analytics.loading && !analytics.data && <Skeleton />}
      {analytics.data && <Summary data={analytics.data} lang={lang} />}

      <h2 className="section-title">{bt("operations", lang)}</h2>
      {operations.data && operations.data.length === 0 && <div className="hint">{bt("no_operations", lang)}</div>}
      {operations.data?.map((operation) => (
        <OperationRow
          key={`${operation.type}-${operation.id}`}
          operation={operation}
          tz={tz}
          lang={lang}
          onDeleted={() => setDeletedVersion((value) => value + 1)}
        />
      ))}

      <button type="button" className="fab" onClick={onAddExpense}>
        + {bt("add_expense", lang)}
      </button>
    </div>
  );
}

function Summary({ data, lang }: { data: Analytics; lang: Language }) {
  const money = (value: string) => formatPrice(value, lang);
  // Минус только у ненулевых списаний: «− 0 сум» выглядит как ошибка.
  const minus = (value: string) => (Number(value) ? `− ${money(value)}` : money(value));
  const hours = (minutes: number) => String(Math.round(minutes / 6) / 10).replace(".", ",");
  const statRows: [BarberTextKey, number][] = [
    ["stat_completed", data.appointments.completed],
    ["stat_no_show", data.appointments.no_show],
    ["stat_cancelled_client", data.appointments.cancelled_by_client],
    ["stat_cancelled_barber", data.appointments.cancelled_by_barber],
    ...(data.appointments.expired > 0 ? ([["stat_expired", data.appointments.expired]] as [BarberTextKey, number][]) : []),
    ["stat_upcoming", data.appointments.upcoming],
  ];
  return (
    <>
      <div className="card">
        <div className="row__label">{bt("income", lang)}</div>
        <div className="big-number">{money(data.income)}</div>
        <div className="rows" style={{ padding: 0 }}>
          {Number(data.income_prepayments) > 0 && <Row label={bt("income_prepayments", lang)} value={money(data.income_prepayments)} />}
          <Row label={bt("income_payments", lang)} value={money(data.income_payments)} />
          <Row
            label={`${bt("refunds", lang)}${data.refunds.clients ? ` · ${bt("refund_clients", lang, { n: String(data.refunds.clients) })}` : ""}`}
            value={minus(data.refunds.amount)}
          />
          <Row label={bt("expenses", lang)} value={minus(data.expenses)} />
          {Number(data.discounts) > 0 && <Row label={bt("discounts", lang)} value={money(data.discounts)} />}
          <Row label={bt("profit", lang)} value={money(data.profit)} strong />
        </div>
      </div>

      <div className="stats-grid">
        <Stat label={bt("average_check", lang)} value={money(data.average_check)} />
        <Stat label={bt("load", lang)} value={`${data.load.percent}%`} />
        <Stat label={bt("clients_new", lang)} value={String(data.clients.new)} />
        <Stat label={bt("clients_returning", lang)} value={String(data.clients.returning)} />
      </div>
      <div className="hint">
        {bt("load_hint", lang, { booked: hours(data.load.booked_minutes), working: hours(data.load.working_minutes) })}
      </div>

      <LinkStatsCard title={bt("link_stats", lang)} stats={data.link} lang={lang} />

      <div className="card rows">
        <div className="row">
          <span className="row__label" style={{ fontWeight: 700, color: "var(--text)" }}>{bt("stats_appointments", lang)}</span>
          <span className="row__value">{data.appointments.total}</span>
        </div>
        {statRows.map(([key, value]) => (
          <Row key={key} label={bt(key, lang)} value={String(value)} />
        ))}
      </div>

      {data.top_services.by_count.length > 0 && (
        <div className="card rows">
          <div className="row">
            <span className="row__label" style={{ fontWeight: 700, color: "var(--text)" }}>{bt("top_by_count", lang)}</span>
          </div>
          {data.top_services.by_count.map((row) => (
            <Row key={row.service_id} label={row.name} value={`${bt("visits_count", lang, { n: String(row.count) })} · ${money(row.revenue)}`} />
          ))}
        </div>
      )}
      {data.top_services.by_revenue.length > 1 && (
        <div className="card rows">
          <div className="row">
            <span className="row__label" style={{ fontWeight: 700, color: "var(--text)" }}>{bt("top_by_revenue", lang)}</span>
          </div>
          {data.top_services.by_revenue.map((row) => (
            <Row key={row.service_id} label={row.name} value={money(row.revenue)} />
          ))}
        </div>
      )}
    </>
  );
}

export function LinkStatsCard({ title, stats, lang }: { title: string; stats: LinkStats; lang: Language }) {
  return (
    <>
      <div className="card rows">
        <div style={{ fontWeight: 700 }}>{title}</div>
        <Row label={bt("link_opened", lang)} value={String(stats.opened)} />
        <Row label={bt("link_registered", lang)} value={String(stats.registered)} />
        <Row label={bt("link_booked", lang)} value={String(stats.booked)} />
      </div>
      <div className="hint">{bt("link_stats_hint", lang)}</div>
    </>
  );
}

export function Row({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="row">
      <span className="row__label">{label}</span>
      <span className="row__value" style={strong ? { fontWeight: 700, fontSize: 18 } : undefined}>
        {value}
      </span>
    </div>
  );
}

export function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="stat">
      <span className="stat__value">{value}</span>
      <span className="stat__label">{label}</span>
    </div>
  );
}

const OPERATION_LABEL: Record<Operation["type"], BarberTextKey> = {
  prepayment: "op_prepayment",
  payment: "op_payment",
  refund: "op_refund",
  expense: "op_expense",
};

function OperationRow({ operation, tz, lang, onDeleted }: { operation: Operation; tz: string; lang: Language; onDeleted: () => void }) {
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const outgoing = operation.type === "refund" || operation.type === "expense";
  const when =
    operation.type === "expense"
      ? dayTitle(operation.at, lang)
      : `${dayTitle(dayOf(operation.at, tz), lang)} · ${timeOf(operation.at, tz)}`;
  const details =
    operation.type === "expense"
      ? [bt(`cat_${operation.category ?? "other"}` as BarberTextKey, lang), operation.comment].filter(Boolean).join(" · ")
      : [operation.client, operation.service].filter(Boolean).join(" · ");

  async function remove() {
    try {
      await barberApi.deleteExpense(operation.id);
      onDeleted();
    } catch (caught) {
      setError(caught);
    }
  }

  return (
    <div className="list-row" style={{ cursor: operation.type === "expense" ? "pointer" : "default", flexWrap: "wrap" }} onClick={() => operation.type === "expense" && setConfirm(true)}>
      <span className="list-row__main">
        <span className="list-row__title">{bt(OPERATION_LABEL[operation.type], lang)}</span>
        <span className="list-row__sub">{[when, details].filter(Boolean).join(" · ")}</span>
      </span>
      <span className="price" style={outgoing ? { color: "var(--status-cancelled)" } : undefined}>
        {outgoing ? "− " : "+ "}
        {formatPrice(operation.amount, lang)}
      </span>
      {confirm && (
        <div className="actions" style={{ width: "100%" }} onClick={(event) => event.stopPropagation()}>
          <button type="button" className="button button--small button--danger" onClick={remove}>
            {bt("delete", lang)}
          </button>
          <button type="button" className="button button--small button--secondary" onClick={() => setConfirm(false)}>
            {bt("cancel_action", lang)}
          </button>
        </div>
      )}
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}

function rangeTitle(preset: Preset, range: Range, lang: Language): string {
  const month = (day: string) => MONTHS_NOMINATIVE[lang][new Date(`${day}T00:00:00Z`).getUTCMonth()];
  if (preset === "month") return `${month(range.from)} ${range.from.slice(0, 4)}`;
  return `${dayNumber(range.from)} ${month(range.from).toLowerCase()} – ${dayNumber(range.to)} ${month(range.to).toLowerCase()}`;
}
