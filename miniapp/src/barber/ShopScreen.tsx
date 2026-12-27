/**
 * Раздел «Барбершоп» для владельца (3.16): сводка с доходом и расходами шопа и цифрами по мастерам,
 * состав и приглашения, вся база клиентов шопа, уведомления. Цифры считает сервер (finance/shop_report.py).
 */

import { useEffect, useState } from "react";

import { formatPrice, todayIn } from "../format";
import { openExternalLink } from "../telegram";
import type { Language } from "../types";
import { ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { ExportButton } from "./ClientsTab";
import { describeError } from "./errors";
import { LinkStatsCard, Row, Stat } from "./FinanceTab";
import { periodFor, type Preset } from "./periods";
import { bt, type BarberTextKey } from "./texts";
import type { BarberPay, PayType, Shop, ShopReport } from "./types";
import { Field, Notice, PhotoField, Segmented, TextArea, Toggle } from "./ui";

type Section = "summary" | "barbers" | "clients" | "settings";

const PRESETS: { value: Preset; label: BarberTextKey }[] = [
  { value: "today", label: "period_today" },
  { value: "week", label: "period_week" },
  { value: "month", label: "period_month" },
  { value: "days90", label: "period_90" },
];

interface Props {
  tz: string;
  lang: Language;
  refreshKey: number;
  onBack: () => void;
  onAddExpense: () => void;
  onManage: (barber: { workspace_id: string; display_name: string }) => void;
  /** Настройки шопа сохранены — кабинет возвращает на главную. */
  onDone: () => void;
}

export function ShopScreen({ tz, lang, refreshKey, onBack, onAddExpense, onManage, onDone }: Props) {
  const [section, setSection] = useState<Section>("summary");
  const [version, setVersion] = useState(0);
  const shopLoad = useLoad(() => barberApi.shop(), [version]);
  const shop = shopLoad.data;

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={shop?.display_name ?? bt("shop", lang)} subtitle={bt("shop", lang)} onBack={onBack} />
      <div className="content">
        <Segmented
          value={section}
          onChange={setSection}
          options={(["summary", "barbers", "clients", "settings"] as const).map((value) => ({ value, label: bt(`shop_tab_${value}`, lang) }))}
        />
        {shopLoad.error && <Notice>{describeError(shopLoad.error, lang)}</Notice>}
        {!shop && !shopLoad.error && <Skeleton />}
        {shop && section === "summary" && <Summary tz={tz} lang={lang} refreshKey={refreshKey} onAddExpense={onAddExpense} />}
        {shop && section === "barbers" && <Barbers shop={shop} lang={lang} onChanged={() => setVersion((value) => value + 1)} onManage={onManage} />}
        {shop && section === "clients" && <Clients lang={lang} />}
        {shop && section === "settings" && <Settings shop={shop} lang={lang} onSaved={onDone} />}
      </div>
    </div>
  );
}

// --- Сводка --------------------------------------------------------------------------------

function Summary({ tz, lang, refreshKey, onAddExpense }: { tz: string; lang: Language; refreshKey: number; onAddExpense: () => void }) {
  const today = todayIn(tz);
  const [preset, setPreset] = useState<Preset>("month");
  const [deleted, setDeleted] = useState(0);
  const range = periodFor(preset, today);
  const report = useLoad(() => barberApi.shopReport(range.from, range.to), [range.from, range.to, refreshKey, deleted]);
  const expenses = useLoad(() => barberApi.shopExpenses(range.from, range.to), [range.from, range.to, refreshKey, deleted]);
  const reportPeriod = report.data?.period;
  const money = (value: string) => formatPrice(value, lang);
  const minus = (value: string) => (Number(value) ? `− ${money(value)}` : money(value));

  async function remove(id: string) {
    await barberApi.deleteShopExpense(id);
    setDeleted((value) => value + 1);
  }

  return (
    <>
      <div className="chips" role="group">
        {PRESETS.map((item) => (
          <button key={item.value} type="button" className="chip-button" aria-pressed={preset === item.value} onClick={() => setPreset(item.value)}>
            {bt(item.label, lang)}
          </button>
        ))}
      </div>
      {report.error && <Notice>{describeError(report.error, lang)}</Notice>}
      {report.loading && !report.data && <Skeleton />}
      {report.data && (
        <>
          <div className="card">
            <div className="row__label">{bt("shop_income", lang)}</div>
            <div className="big-number">{money(report.data.totals.income)}</div>
            <div className="rows" style={{ padding: 0 }}>
              <Row label={bt("refunds", lang)} value={minus(report.data.totals.refunds)} />
              <Row label={bt("shop_barber_expenses", lang)} value={minus(report.data.totals.barber_expenses)} />
              <Row label={bt("shop_expenses", lang)} value={minus(report.data.totals.shop_expenses)} />
              <Row label={bt("profit", lang)} value={money(report.data.totals.profit)} strong />
              {Number(report.data.totals.salaries_due) > 0 && <Row label={bt("salaries_due", lang)} value={money(report.data.totals.salaries_due)} />}
            </div>
          </div>
          <div className="stats-grid">
            <Stat label={bt("stat_completed", lang)} value={String(report.data.totals.completed)} />
            <Stat label={bt("shop_tab_clients", lang)} value={String(report.data.totals.clients)} />
            <Stat label={bt("shop_cancelled", lang)} value={String(report.data.totals.cancelled)} />
            <Stat label={bt("stat_no_show", lang)} value={String(report.data.totals.no_show)} />
          </div>
          <Leaders report={report.data} lang={lang} />
          <LinkStatsCard title={bt("shop_link_stats", lang)} stats={report.data.shop_link} lang={lang} />
          <h2 className="section-title">{bt("shop_by_barber", lang)}</h2>
          {report.data.barbers.map((row) => (
            <div key={row.workspace_id} className="card">
              <div className="service__head">
                <span className="service__name">
                  {row.display_name}
                  {row.left ? ` · ${bt("shop_left_badge", lang)}` : ""}
                </span>
                <span className="price">{money(row.income)}</span>
              </div>
              <div className="hint">
                {bt("shop_barber_line", lang, {
                  clients: String(row.clients),
                  completed: String(row.completed),
                  cancelled: String(row.cancelled),
                  no_show: String(row.no_show),
                })}
                <br />
                {bt("shop_barber_link", lang, { opened: String(row.link.opened), booked: String(row.link.booked) })}
              </div>
              {row.pay && reportPeriod && (
                <BarberPayBlock
                  workspaceId={row.workspace_id}
                  pay={row.pay}
                  period={reportPeriod}
                  lang={lang}
                  onChanged={() => setDeleted((value) => value + 1)}
                />
              )}
            </div>
          ))}
        </>
      )}

      <h2 className="section-title">{bt("shop_expenses", lang)}</h2>
      {expenses.data && expenses.data.length === 0 && <div className="hint">{bt("no_shop_expenses", lang)}</div>}
      {expenses.data?.map((expense) => (
        <div key={expense.id} className="list-row" style={{ cursor: "default" }}>
          <span className="list-row__main">
            <span className="list-row__title">{bt(`cat_${expense.category}`, lang)}</span>
            <span className="list-row__sub">{[expense.occurred_on, expense.comment].filter(Boolean).join(" · ")}</span>
          </span>
          <span className="price">− {money(expense.amount)}</span>
          <button type="button" className="icon-button" aria-label={bt("delete", lang)} onClick={() => remove(expense.id)}>
            ×
          </button>
        </div>
      ))}
      <button type="button" className="fab" onClick={onAddExpense}>
        + {bt("add_shop_expense", lang)}
      </button>
    </>
  );
}

function BarberPayBlock({
  workspaceId,
  pay,
  period,
  lang,
  onChanged,
}: {
  workspaceId: string;
  pay: BarberPay;
  period: ShopReport["period"];
  lang: Language;
  onChanged: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [payType, setPayType] = useState<PayType>(pay.type);
  const [value, setValue] = useState(pay.type ? String(Number(pay.value)) : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const money = (amount: string) => formatPrice(amount, lang);

  async function attempt(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      onChanged();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const terms =
    pay.type === "percent"
      ? bt("pay_percent_line", lang, { value: String(Number(pay.value)) })
      : pay.type === "fixed"
        ? bt("pay_fixed_line", lang, { value: money(pay.value) })
        : bt("pay_none", lang);

  return (
    <>
      <div className="hint">
        {terms}
        {pay.type && (
          <>
            <br />
            {bt("pay_due_line", lang, { earned: money(pay.earned), paid: money(pay.paid), due: money(pay.due) })}
          </>
        )}
      </div>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      {editing ? (
        <>
          <Segmented
            value={payType}
            onChange={setPayType}
            options={[
              { value: "", label: bt("pay_type_none", lang) },
              { value: "percent", label: bt("pay_type_percent", lang) },
              { value: "fixed", label: bt("pay_type_fixed", lang) },
            ]}
          />
          {payType && (
            <Field
              label={bt(payType === "percent" ? "pay_percent_label" : "pay_fixed_label", lang)}
              hint={payType === "fixed" ? bt("pay_fixed_hint", lang) : undefined}
              inputMode="decimal"
              value={value}
              onChange={(event) => setValue(event.target.value.replace(/[^\d.]/g, ""))}
            />
          )}
          <div className="actions">
            <button
              type="button"
              className="button button--small"
              disabled={busy}
              onClick={() =>
                attempt(async () => {
                  await barberApi.setBarberPay(workspaceId, payType, value);
                  setEditing(false);
                })
              }
            >
              {bt("save", lang)}
            </button>
            <button type="button" className="button button--small button--secondary" onClick={() => setEditing(false)}>
              {bt("cancel_action", lang)}
            </button>
          </div>
        </>
      ) : (
        <div className="actions">
          {Number(pay.due) > 0 && (
            <button
              type="button"
              className="button button--small"
              disabled={busy}
              onClick={() => attempt(() => barberApi.payBarber(workspaceId, period.date_from, period.date_to))}
            >
              {bt("pay_button_paid", lang, { due: money(pay.due) })}
            </button>
          )}
          <button type="button" className="button button--small button--secondary" onClick={() => setEditing(true)}>
            {bt("pay_setup", lang)}
          </button>
        </div>
      )}
      {Number(pay.due) > 0 && !editing && <div className="hint">{bt("pay_paid_hint", lang)}</div>}
    </>
  );
}

function Leaders({ report, lang }: { report: ShopReport; lang: Language }) {
  const name = (id: string | null) => report.barbers.find((row) => row.workspace_id === id)?.display_name;
  const rows: [BarberTextKey, string | undefined][] = [
    ["leader_clients", name(report.leaders.clients)],
    ["leader_income", name(report.leaders.income)],
    ["leader_cancelled", name(report.leaders.cancelled)],
  ];
  if (rows.every(([, value]) => !value)) return null;
  return (
    <div className="card rows">
      <div style={{ fontWeight: 700 }}>{bt("shop_leaders", lang)}</div>
      {rows.map(([label, value]) => value && <Row key={label} label={bt(label, lang)} value={value} />)}
    </div>
  );
}

// --- Мастера -------------------------------------------------------------------------------

function Barbers({
  shop,
  lang,
  onChanged,
  onManage,
}: {
  shop: Shop;
  lang: Language;
  onChanged: () => void;
  onManage: Props["onManage"];
}) {
  const [invite, setInvite] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const full = shop.barbers_count >= shop.max_barbers;

  async function attempt(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught);
    }
  }

  return (
    <>
      {shop.link && <LinkCard title={bt("shop_link", lang)} link={shop.link} lang={lang} />}
      <div className="hint">{bt("shop_barbers_count", lang, { n: String(shop.barbers_count), max: String(shop.max_barbers) })}</div>
      {shop.barbers.map((barber) => (
        <div key={barber.workspace_id} className="card">
          <div className="service__head">
            <span className="service__name">{barber.display_name}</span>
            {barber.is_owner ? (
              <span className="tag">{bt("shop_owner_badge", lang)}</span>
            ) : (
              <button type="button" className="button button--small button--outline-danger" onClick={() => setRemoving(barber.workspace_id)}>
                {bt("shop_remove", lang)}
              </button>
            )}
          </div>
          <div className="hint">@{barber.slug}</div>
          {!barber.is_owner && barber.status !== "stopped" && (
            <button type="button" className="button button--small button--secondary" onClick={() => onManage(barber)}>
              {bt("shop_manage", lang)}
            </button>
          )}
          {removing === barber.workspace_id && (
            <>
              <Notice tone="info">{bt("shop_remove_confirm", lang, { name: barber.display_name })}</Notice>
              <div className="actions">
                <button
                  type="button"
                  className="button button--small button--danger"
                  onClick={() =>
                    attempt(async () => {
                      await barberApi.removeShopBarber(barber.workspace_id);
                      setRemoving(null);
                      onChanged();
                    })
                  }
                >
                  {bt("shop_remove", lang)}
                </button>
                <button type="button" className="button button--small button--secondary" onClick={() => setRemoving(null)}>
                  {bt("cancel_action", lang)}
                </button>
              </div>
            </>
          )}
        </div>
      ))}
      {full ? (
        <div className="hint">{bt("shop_full", lang)}</div>
      ) : (
        <button type="button" className="button" onClick={() => attempt(async () => setInvite((await barberApi.shopInvite()).url))}>
          {bt("shop_invite", lang)}
        </button>
      )}
      {invite && <LinkCard title={bt("shop_invite", lang)} link={invite} lang={lang} hint={bt("shop_invite_hint", lang)} />}
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </>
  );
}

function LinkCard({ title, link, lang, hint }: { title: string; link: string; lang: Language; hint?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="card">
      <div style={{ fontWeight: 700 }}>{title}</div>
      <div className="link-box">{link}</div>
      {hint && <div className="hint">{hint}</div>}
      <div className="actions">
        <button type="button" className="button button--small" onClick={() => openExternalLink(`https://t.me/share/url?url=${encodeURIComponent(link)}`)}>
          {bt("share", lang)}
        </button>
        <button
          type="button"
          className="button button--small button--secondary"
          onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(true), () => setCopied(false))}
        >
          {copied ? bt("copied", lang) : bt("copy", lang)}
        </button>
      </div>
    </div>
  );
}

// --- Клиенты всего шопа -----------------------------------------------------------------------

const SEARCH_DELAY_MS = 300;

function Clients({ lang }: { lang: Language }) {
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [query]);
  const { data, error, loading } = useLoad(() => barberApi.shopClients(debounced), [debounced]);

  return (
    <>
      <div className="hint">{bt("shop_clients_hint", lang)}</div>
      <ExportButton lang={lang} run={barberApi.exportShopClients} />
      <Field label={bt("search_client", lang)} type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && data.results.length === 0 && <div className="empty">{bt("no_clients", lang)}</div>}
      {data?.results.map((client) => (
        <div key={client.id} className="list-row" style={{ cursor: "default" }}>
          <span className="list-row__main">
            <span className="list-row__title">{client.name}</span>
            <span className="list-row__sub">
              {[client.phone, client.barber, bt("visits_count", lang, { n: String(client.visits) })].filter(Boolean).join(" · ")}
            </span>
          </span>
        </div>
      ))}
    </>
  );
}

// --- Название, описание, адрес, ссылка и уведомления -----------------------------------------

function Settings({ shop, lang, onSaved }: { shop: Shop; lang: Language; onSaved: () => void }) {
  return (
    <>
      <Cover shop={shop} lang={lang} />
      <Details shop={shop} lang={lang} onSaved={onSaved} />
      <Notifications shop={shop} lang={lang} />
    </>
  );
}

/** Фото наверху страницы салона, которую открывают клиенты. */
function Cover({ shop, lang }: { shop: Shop; lang: Language }) {
  const [url, setUrl] = useState(shop.photo);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<Shop>) {
    setBusy(true);
    setError(null);
    try {
      setUrl((await action()).photo);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <PhotoField
        label={bt("shop_photo", lang)}
        url={url}
        disabled={busy}
        lang={lang}
        onPick={(file) => void run(() => barberApi.setShopPhoto(file))}
        onRemove={() => void run(() => barberApi.deleteShopPhoto())}
      />
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}

function Details({ shop, lang, onSaved }: { shop: Shop; lang: Language; onSaved: () => void }) {
  const [form, setForm] = useState({ display_name: shop.display_name, description: shop.description, address: shop.address, slug: shop.slug });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const set = (field: keyof typeof form) => (value: string) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await barberApi.updateShop({ ...form, slug: form.slug.trim().toLowerCase() });
      onSaved();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <Field label={bt("shop_name", lang)} value={form.display_name} maxLength={128} onChange={(event) => set("display_name")(event.target.value)} />
      <TextArea label={bt("shop_about", lang)} value={form.description} maxLength={1000} onChange={set("description")} />
      <Field label={bt("address", lang)} value={form.address} maxLength={255} onChange={(event) => set("address")(event.target.value)} />
      <Field label={bt("slug", lang)} value={form.slug} maxLength={32} autoCapitalize="none" onChange={(event) => set("slug")(event.target.value)} />
      <div className="hint">{bt("shop_slug_hint", lang)}</div>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      <button type="button" className="button" disabled={busy || !form.display_name.trim() || !form.slug.trim()} onClick={save}>
        {bt("save", lang)}
      </button>
    </div>
  );
}

function Notifications({ shop, lang }: { shop: Shop; lang: Language }) {
  const [values, setValues] = useState({ notify_summary: shop.notify_summary, notify_other_bookings: shop.notify_other_bookings });
  const [error, setError] = useState<unknown>(null);

  async function change(key: keyof typeof values, value: boolean) {
    setValues((current) => ({ ...current, [key]: value })); // переключатель реагирует сразу
    setError(null);
    try {
      await barberApi.updateShop({ [key]: value });
    } catch (caught) {
      setValues((current) => ({ ...current, [key]: !value }));
      setError(caught);
    }
  }

  return (
    <div className="card">
      <Toggle label={bt("notify_summary", lang)} checked={values.notify_summary} onChange={(value) => change("notify_summary", value)} />
      <Toggle label={bt("notify_other_bookings", lang)} checked={values.notify_other_bookings} onChange={(value) => change("notify_other_bookings", value)} />
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}
