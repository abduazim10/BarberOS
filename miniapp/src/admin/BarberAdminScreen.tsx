import { useEffect, useState } from "react";

import { describeError } from "../barber/errors";
import { Field, Notice, Segmented } from "../barber/ui";
import { addDays, dayOf, formatPrice, todayIn } from "../format";
import type { Language } from "../types";
import { ReviewList, type ReviewsPayload } from "../reviews";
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

/** Карточка барбера в админке: подписка, тариф, время на оплату, предоплата услуг, отзывы, экспорт. */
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
  // «Продлить до даты» не может сократить подписку (D42): дата — только позже текущей «активен до».
  const currentUntil = barber?.active_until ? dayOf(barber.active_until, "Asia/Tashkent") : null;
  const earliestExtension = currentUntil && currentUntil >= today ? addDays(currentUntil, 1) : today;
  const [extendUntil, setExtendUntil] = useState(addDays(today, 30));

  useEffect(() => {
    if (!barber) return;
    setPlan(barber.plan ?? (barber.shop ? "SHOP_1" : "TARIFF_1"));
    setPaymentWindow(String(barber.payment_window_min));
    const base = barber.active_until ? dayOf(barber.active_until, "Asia/Tashkent") : today;
    setExtendUntil(addDays(base > today ? base : today, 30));
  }, [barber, today]);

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
  const owner = barber.owner;
  // Подписку барбера шопа ведёт владелец шопа (D46): у барбера шопа эти кнопки скрыты.
  const managedByShop = barber.shop !== null && !barber.shop.is_owner;
  // Предоплату пока не продаём (D74): её настройки видны только у тарифа с предоплатой.
  const prepaid = barber.plan?.endsWith("_2") ?? false;
  const rows: [string, string][] = [
    [at("owner", lang), owner ? [owner.name, owner.username && `@${owner.username}`].filter(Boolean).join(" · ") || "—" : at("left_shop", lang)],
    [at("phone", lang), owner?.phone || "—"],
    ...(barber.shop
      ? ([[at(barber.plan === "SALON_1" ? "plan_SALON_1" : "plan_SHOP_1", lang), `${barber.shop.name} · ${at(barber.shop.is_owner ? "shop_owner" : "shop_member", lang)}`]] as [string, string][])
      : []),
    [at("plan", lang), barber.plan ? at(`plan_${barber.plan}`, lang) : "—"],
    [at("active_until", lang), formatDate(barber.active_until)],
    ...(prepaid
      ? ([
          [at("payment_window", lang), at("minutes", lang, { n: String(barber.payment_window_min) })],
          [at("card", lang), at(barber.has_card ? "yes" : "no", lang)],
        ] as [string, string][])
      : []),
  ];
  const planCodes: PlanCode[] = barber.shop ? ["SHOP_1", "SALON_1"] : ["TARIFF_1", "MASTER_1"];
  const planOptions = planCodes.map((code) => ({ value: code, label: at(`plan_${code}`, lang) }));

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

        {barber.shop?.is_owner && <ShopCard shopId={barber.shop.id} lang={lang} />}
        {managedByShop && <div className="hint">{at("shop_managed_hint", lang)}</div>}

        {!managedByShop && (canActivate || canResume) && (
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

        {isActive && !managedByShop && (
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
              <Field
                label={at("until_date", lang)}
                type="date"
                min={earliestExtension}
                value={extendUntil}
                onChange={(event) => setExtendUntil(event.target.value)}
              />
              <button
                type="button"
                className="button button--small button--secondary"
                disabled={busy || extendUntil < earliestExtension}
                onClick={() => run("extend", { until: extendUntil })}
              >
                {at("extend_to_date", lang)}
              </button>
            </div>

            <div className="card">
              <div style={{ fontWeight: 700 }}>{at("plan", lang)}</div>
              <Segmented value={plan} onChange={setPlan} options={planOptions} />
              <button type="button" className="button button--small button--secondary" disabled={busy || plan === barber.plan} onClick={() => run("plan", { plan })}>
                {at("save", lang)}
              </button>
              {prepaid && (
                <>
                  <Field label={`${at("payment_window", lang)}, мин`} type="number" min={5} max={1440} value={paymentWindow} onChange={(event) => setPaymentWindow(event.target.value)} />
                  <button
                    type="button"
                    className="button button--small button--secondary"
                    disabled={busy || Number(paymentWindow) === barber.payment_window_min}
                    onClick={() => run("payment-window", { minutes: Number(paymentWindow) })}
                  >
                    {at("save", lang)}
                  </button>
                </>
              )}
            </div>
          </>
        )}

        <button type="button" className="button button--small button--secondary" disabled={busy} onClick={() => run("export", {}, at("export_sent", lang))}>
          {at("export", lang)}
        </button>
        {managedByShop && owner && (
          <button type="button" className="button button--small button--outline-danger" disabled={busy} onClick={() => run("leave-shop")}>
            {at("leave_shop", lang)}
          </button>
        )}
        {isActive && !managedByShop && (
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

        {prepaid && barber.services.length > 0 && (
          <>
            <h2 className="section-title">{at("services_title", lang)}</h2>
            {barber.services.map((service) => (
              <ServicePrepayment key={service.id} barberId={barberId} service={service} lang={lang} />
            ))}
          </>
        )}

        <h2 className="section-title">{at("reviews_title", lang)}</h2>
        <BarberReviews barberId={barberId} tz={barber.timezone} lang={lang} />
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

/** Отзывы барбера: админ может скрыть оскорбительный отзыв или вернуть его (D40). */
function BarberReviews({ barberId, tz, lang }: { barberId: string; tz: string; lang: Language }) {
  const { data: loaded, error: loadError } = useLoad(() => adminApi.reviews(barberId), [barberId]);
  const [data, setData] = useState<ReviewsPayload | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const shown = data ?? loaded;

  async function toggle(reviewId: string, hidden: boolean) {
    setBusyId(reviewId);
    setError(null);
    try {
      setData(await adminApi.setReviewHidden(barberId, reviewId, hidden));
    } catch (caught) {
      setError(caught);
    } finally {
      setBusyId(null);
    }
  }

  if (loadError) return <Notice>{describeError(loadError, lang)}</Notice>;
  if (!shown) return <Skeleton />;
  return (
    <>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      <ReviewList
        data={shown}
        tz={tz}
        lang={lang}
        action={(review) => (
          <button
            type="button"
            className={`button button--small ${review.hidden ? "button--secondary" : "button--outline-danger"}`}
            disabled={busyId === review.id}
            onClick={() => toggle(review.id, !review.hidden)}
          >
            {at(review.hidden ? "review_show" : "review_hide", lang)}
          </button>
        )}
      />
    </>
  );
}

/** Барбершоп в карточке владельца: состав, лимит барберов, приглашение в шоп. */
function ShopCard({ shopId, lang }: { shopId: string; lang: Language }) {
  const [version, setVersion] = useState(0);
  const { data: shop } = useLoad(() => adminApi.shop(shopId), [shopId, version]);
  const [limit, setLimit] = useState("");
  const [link, setLink] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (shop) setLimit(String(shop.max_barbers));
  }, [shop]);

  async function attempt(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      setVersion((value) => value + 1);
    } catch (caught) {
      setError(caught);
    }
  }

  if (!shop) return null;
  return (
    <div className="card">
      <div style={{ fontWeight: 700 }}>{shop.display_name}</div>
      <div className="hint">{at("shop_barbers_count", lang, { n: String(shop.barbers_count), max: String(shop.max_barbers) })}</div>
      <div className="hint">{at("shop_monthly_price", lang, { price: formatPrice(shop.monthly_price, lang) })}</div>
      {shop.link && <div className="link-box">{shop.link}</div>}
      <Field label={at("max_barbers", lang)} type="number" min={1} max={100} value={limit} onChange={(event) => setLimit(event.target.value)} />
      <button
        type="button"
        className="button button--small button--secondary"
        disabled={Number(limit) === shop.max_barbers || !(Number(limit) >= 1)}
        onClick={() => attempt(() => adminApi.setShopLimit(shop.id, Number(limit)))}
      >
        {at("save", lang)}
      </button>
      <button
        type="button"
        className="button button--small"
        disabled={shop.barbers_count >= shop.max_barbers}
        onClick={() => attempt(async () => setLink((await adminApi.createInvite({ shop_id: shop.id })).url))}
      >
        {at("invite_to_shop", lang)}
      </button>
      {link && <div className="link-box">{link}</div>}
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}
