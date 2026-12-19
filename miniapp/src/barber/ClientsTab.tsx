import { useEffect, useState } from "react";

import type { Language } from "../types";
import { Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { BarberClient } from "./types";
import { Field, Notice } from "./ui";

const SEARCH_DELAY_MS = 300;

/** Список клиентов с поиском по имени и телефону. Используется во вкладке и при ручной записи. */
export function ClientList({ lang, refreshKey, onPick }: { lang: Language; refreshKey: number; onPick: (client: BarberClient) => void }) {
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [query]);
  const { data, error, loading } = useLoad(() => barberApi.clients(debounced), [debounced, refreshKey]);

  return (
    <>
      <Field label={bt("search_client", lang)} type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      {error && <Notice>{describeError(error, lang)}</Notice>}
      {loading && !data && <Skeleton />}
      {data && data.results.length === 0 && <div className="empty">{bt("no_clients", lang)}</div>}
      {data?.results.map((client) => (
        <button key={client.id} type="button" className="list-row" onClick={() => onPick(client)}>
          <span className="list-row__main">
            <span className="list-row__title">{client.name}</span>
            <span className="list-row__sub">{client.phone || "—"}</span>
          </span>
          <span className="tags">
            {client.is_blocked && <span className="chip chip--cancelled">{bt("badge_blocked", lang)}</span>}
            {!client.has_telegram && <span className="tag">{bt("badge_no_telegram", lang)}</span>}
          </span>
        </button>
      ))}
    </>
  );
}

/** Новый клиент без Telegram: имя обязательно, телефон по желанию (раздел 3.13). */
export function NewClientForm({ lang, onCreated }: { lang: Language; onCreated: (client: BarberClient) => void }) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      onCreated(await barberApi.createClient(name.trim(), phone.trim()));
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <div style={{ fontWeight: 700 }}>{bt("new_client", lang)}</div>
      <Field label={bt("client_name", lang)} value={name} maxLength={128} onChange={(event) => setName(event.target.value)} />
      <Field label={bt("phone_optional", lang)} type="tel" inputMode="tel" value={phone} placeholder="+998 90 123 45 67" onChange={(event) => setPhone(event.target.value)} />
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      <button type="button" className="button button--small" disabled={busy || !name.trim()} onClick={create}>
        {bt("add_client", lang)}
      </button>
    </div>
  );
}

/** «Скачать Excel»: файл с базой приходит в чат с ботом (3.16, п. 7). */
export function ExportButton({ lang, run }: { lang: Language; run: () => Promise<{ clients: number }> }) {
  const [state, setState] = useState<"idle" | "busy" | "sent">("idle");
  const [error, setError] = useState<unknown>(null);
  async function start() {
    setState("busy");
    setError(null);
    try {
      await run();
      setState("sent");
    } catch (caught) {
      setError(caught);
      setState("idle");
    }
  }
  return (
    <>
      <button type="button" className="button button--small button--secondary" disabled={state === "busy"} onClick={start}>
        {bt(state === "sent" ? "export_sent_to_bot" : "export_excel", lang)}
      </button>
      {error !== null && <Notice>{describeError(error, lang)}</Notice>}
    </>
  );
}
