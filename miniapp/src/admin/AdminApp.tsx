/**
 * Админ-панель (раздел 3.10). Открывается кнопкой «Админ-панель» в боте: ?mode=admin.
 * Доступ проверяет сервер: только ADMIN_TELEGRAM_IDS и админская сессия на 30 минут.
 * Вкладки: барберы, приглашения, тарифы, журнал.
 */

import { useState } from "react";

import { describeError } from "../barber/errors";
import { Field, Notice, Segmented } from "../barber/ui";
import { formatPrice } from "../format";
import { useScreenDirection } from "../motion";
import { openExternalLink } from "../telegram";
import type { Language } from "../types";
import { BrandMark, LanguageSwitch, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { adminApi, type AdminPlan, type AuditEntry, type BarberStatus, type InviteKind } from "./api";
import { BarberAdminScreen } from "./BarberAdminScreen";
import { AUDIT_LABELS, at, type AdminTextKey } from "./texts";
import { StatusChip, daysLeft, formatDate } from "./ui";

type Tab = "barbers" | "invites" | "plans" | "journal";

const TABS: { tab: Tab; label: AdminTextKey; icon: string }[] = [
  { tab: "barbers", label: "tab_barbers", icon: "M16 19v-1a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v1M10 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z" },
  { tab: "invites", label: "tab_invites", icon: "M4 6h16v12H4zM4 7l8 6 8-6" },
  { tab: "plans", label: "tab_plans", icon: "M7 7h10M7 12h10M7 17h6" },
  { tab: "journal", label: "tab_journal", icon: "M6 4h12v16H6zM9 8h6M9 12h6M9 16h4" },
];

export function AdminApp({ lang, onLanguage }: { lang: Language; onLanguage: (lang: Language) => void }) {
  const [tab, setTab] = useState<Tab>("barbers");
  const [openBarber, setOpenBarber] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  useScreenDirection(openBarber ? ["barbers", "barber"] : ["barbers"]);

  if (openBarber) {
    return (
      <BarberAdminScreen
        barberId={openBarber}
        lang={lang}
        onBack={() => setOpenBarber(null)}
        onChanged={() => setRefresh((value) => value + 1)}
      />
    );
  }

  return (
    <div className="screen screen--tabs">
      <header className="topbar">
        <div className="brand">
          <BrandMark />
          <span className="topbar__title">{at(TABS.find((item) => item.tab === tab)!.label, lang)}</span>
        </div>
        <LanguageSwitch lang={lang} onChange={onLanguage} />
      </header>
      {tab === "barbers" && <BarbersTab lang={lang} refresh={refresh} onOpen={setOpenBarber} />}
      {tab === "invites" && <InvitesTab lang={lang} />}
      {tab === "plans" && <PlansTab lang={lang} />}
      {tab === "journal" && <JournalTab lang={lang} />}
      <nav className="tabbar" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }} aria-label={at("title", lang)}>
        {TABS.map((item) => (
          <button key={item.tab} type="button" aria-current={item.tab === tab ? "page" : undefined} onClick={() => setTab(item.tab)}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d={item.icon} />
            </svg>
            <span>{at(item.label, lang)}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}

// --- Барберы ---------------------------------------------------------------------------------

const FILTERS: { value: BarberStatus | "all"; label: AdminTextKey }[] = [
  { value: "all", label: "filter_all" },
  { value: "pending_activation", label: "status_pending_activation" },
  { value: "active", label: "status_active" },
  { value: "stopped", label: "status_stopped" },
  { value: "pending_deletion", label: "status_pending_deletion" },
];

function BarbersTab({ lang, refresh, onOpen }: { lang: Language; refresh: number; onOpen: (id: string) => void }) {
  const [filter, setFilter] = useState<BarberStatus | "all">("all");
  const { data, error, loading } = useLoad(() => adminApi.barbers(filter === "all" ? undefined : filter), [filter, refresh]);
  return (
    <div className="content">
      <div className="chips" role="group">
        {FILTERS.map((item) => (
          <button key={item.value} type="button" className="chip-button" aria-pressed={filter === item.value} onClick={() => setFilter(item.value)}>
            {at(item.label, lang)}
          </button>
        ))}
      </div>
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && data.length === 0 && <div className="empty">{at("no_barbers", lang)}</div>}
      {data?.map((barber) => {
        const left = barber.active_until ? daysLeft(barber.active_until) : null;
        const term =
          barber.status === "active" && barber.active_until
            ? `${at("until", lang, { date: formatDate(barber.active_until) })} · ${
                left !== null && left < 0 ? at("overdue", lang) : at("days_left", lang, { n: String(left ?? 0) })
              }`
            : "";
        return (
          <button key={barber.id} type="button" className="list-row" onClick={() => onOpen(barber.id)}>
            <span className="list-row__main">
              <span className="list-row__title">{barber.display_name}</span>
              <span className="list-row__sub">
                @{barber.slug}
                {barber.shop ? ` · ${barber.shop.name}` : ""}
                {barber.plan ? ` · ${at(`plan_${barber.plan}`, lang)}` : ""}
                {term ? ` · ${term}` : ""}
              </span>
            </span>
            <StatusChip status={barber.status} lang={lang} />
          </button>
        );
      })}
    </div>
  );
}

// --- Приглашения ---------------------------------------------------------------------------

function InvitesTab({ lang }: { lang: Language }) {
  const [version, setVersion] = useState(0);
  const { data } = useLoad(() => adminApi.invites(), [version]);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // Вид приглашения выбирается при создании (D46): для барбершопа — ещё и лимит барберов.
  const [kind, setKind] = useState<InviteKind>("barber");
  const [maxBarbers, setMaxBarbers] = useState("5");

  async function create() {
    setError(null);
    setCopied(false);
    try {
      const body = kind === "shop" ? { kind, max_barbers: Number(maxBarbers) } : { kind };
      setLink((await adminApi.createInvite(body)).url);
      setVersion((value) => value + 1);
    } catch (caught) {
      setError(caught);
    }
  }

  const statusLabel: Record<string, AdminTextKey> = { active: "invite_active", used: "invite_used", expired: "invite_expired" };
  return (
    <div className="content">
      <Segmented
        value={kind}
        onChange={setKind}
        options={[
          { value: "barber" as const, label: at("invite_kind_barber", lang) },
          { value: "shop" as const, label: at("invite_kind_shop", lang) },
        ]}
      />
      {kind === "shop" && (
        <Field label={at("max_barbers", lang)} type="number" min={1} max={100} value={maxBarbers} onChange={(event) => setMaxBarbers(event.target.value)} />
      )}
      <button type="button" className="button" onClick={create} disabled={kind === "shop" && !(Number(maxBarbers) >= 1)}>
        {at("create_invite", lang)}
      </button>
      {link && (
        <div className="card">
          <div className="link-box">{link}</div>
          <div className="hint">{at("invite_hint", lang)}</div>
          <div className="actions">
            <button type="button" className="button button--small" onClick={() => openExternalLink(`https://t.me/share/url?url=${encodeURIComponent(link)}`)}>
              {at("share", lang)}
            </button>
            <button type="button" className="button button--small button--secondary" onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(true), () => setCopied(false))}>
              {at(copied ? "copied" : "copy", lang)}
            </button>
          </div>
        </div>
      )}
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      {data && data.length === 0 && <div className="hint">{at("no_invites", lang)}</div>}
      {data?.map((invite) => (
        <div key={invite.id} className="list-row" style={{ cursor: "default" }}>
          <span className="list-row__main">
            <span className="list-row__title">
              {formatDate(invite.created_at)}
              {invite.kind === "shop" ? ` · ${at("invite_kind_shop", lang)}` : invite.shop ? ` · ${invite.shop}` : ""}
            </span>
            <span className="list-row__sub">
              {invite.used_by ? `${invite.used_by}${invite.workspace_slug ? ` · @${invite.workspace_slug}` : ""}` : at("until", lang, { date: formatDate(invite.expires_at) })}
            </span>
          </span>
          <span className="tag">{at(statusLabel[invite.status], lang)}</span>
        </div>
      ))}
    </div>
  );
}

// --- Тарифы ----------------------------------------------------------------------------------

function PlansTab({ lang }: { lang: Language }) {
  const { data, error } = useLoad(() => adminApi.plans(), []);
  return (
    <div className="content">
      <div className="hint">{at("plans_hint", lang)}</div>
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {data?.map((plan) => <PlanCard key={plan.code} plan={plan} lang={lang} />)}
    </div>
  );
}

function PlanCard({ plan, lang }: { plan: AdminPlan; lang: Language }) {
  const [price, setPrice] = useState(String(Math.round(Number(plan.price))));
  const [saved, setSaved] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function save() {
    setError(null);
    try {
      const updated = await adminApi.setPlanPrice(plan.code, price.replace(/\s/g, "") || "0");
      setSaved(updated.price);
    } catch (caught) {
      setError(caught);
    }
  }

  return (
    <div className="card">
      <div className="service__head">
        <span className="service__name">{at(`plan_${plan.code}`, lang)}</span>
        <span className="price">{formatPrice(saved ?? plan.price, lang)}</span>
      </div>
      <Field label={at("plan_price", lang)} inputMode="numeric" value={price} onChange={(event) => setPrice(event.target.value)} />
      <button type="button" className="button button--small button--secondary" onClick={save}>
        {at("save", lang)}
      </button>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </div>
  );
}

// --- Журнал ----------------------------------------------------------------------------------

function JournalTab({ lang }: { lang: Language }) {
  const [pages, setPages] = useState(1);
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const { error, loading } = useLoad(async () => {
    const page = await adminApi.audit(pages);
    setEntries((current) => (pages === 1 ? page.results : [...current, ...page.results]));
    setHasMore(Boolean(page.next));
    return page;
  }, [pages]);

  return (
    <div className="content">
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && entries.length === 0 && <Skeleton />}
      {!loading && entries.length === 0 && <div className="empty">{at("no_events", lang)}</div>}
      {entries.map((entry) => (
        <div key={entry.id} className="list-row" style={{ cursor: "default" }}>
          <span className="list-row__main">
            <span className="list-row__title">{AUDIT_LABELS[entry.action]?.[lang] ?? entry.action}</span>
            <span className="list-row__sub">
              {new Intl.DateTimeFormat("ru-RU", { timeZone: "Asia/Tashkent", dateStyle: "short", timeStyle: "short" }).format(new Date(entry.created_at))}
              {typeof entry.details.slug === "string" ? ` · @${entry.details.slug}` : ""}
            </span>
          </span>
        </div>
      ))}
      {hasMore && (
        <button type="button" className="button button--small button--secondary" onClick={() => setPages((value) => value + 1)}>
          {at("load_more", lang)}
        </button>
      )}
    </div>
  );
}
