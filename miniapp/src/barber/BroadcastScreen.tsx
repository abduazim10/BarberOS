/** Рассылка клиентам через бота (D59): всем с Telegram или выбранным, не больше 2 в день. */

import { useState } from "react";

import { dayOf, dayTitle, todayIn } from "../format";
import type { Language } from "../types";
import { ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import { Field, Notice, Segmented, TextArea } from "./ui";

export function BroadcastScreen({ tz, lang, onBack }: { tz: string; lang: Language; onBack: () => void }) {
  const [refresh, setRefresh] = useState(0);
  const info = useLoad(() => barberApi.broadcasts(), [refresh]);
  const [text, setText] = useState("");
  const [mode, setMode] = useState<"all" | "selected">("all");
  const [query, setQuery] = useState("");
  const clients = useLoad(() => (mode === "selected" ? barberApi.clients(query) : Promise.resolve(null)), [mode, query]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState<unknown>(null);

  const left = info.data?.left_today ?? 0;
  const canSend = left > 0 && text.trim().length > 0 && (mode === "all" || selected.size > 0) && !busy;

  async function send() {
    setBusy(true);
    setError(null);
    try {
      const result = await barberApi.sendBroadcast(text.trim(), mode === "selected" ? [...selected] : undefined);
      setSent(result.recipients);
      setText("");
      setSelected(new Set());
      setRefresh((value) => value + 1);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  function toggle(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={bt("broadcast", lang)} onBack={onBack} />
      <div className="content">
        {info.error && <Notice>{describeError(info.error, lang)}</Notice>}
        {!info.data && !info.error && <Skeleton />}
        {info.data && (
          <div className="hint">
            {bt("broadcast_hint", lang, { reachable: String(info.data.reachable), left: String(left) })}
          </div>
        )}
        {sent !== null && <Notice tone="info">{bt("broadcast_sent", lang, { n: String(sent) })}</Notice>}

        <div className="card">
          <TextArea label={bt("broadcast_text", lang)} value={text} maxLength={2000} onChange={setText} />
          <Segmented
            value={mode}
            onChange={setMode}
            options={[
              { value: "all", label: bt("broadcast_all", lang) },
              { value: "selected", label: bt("broadcast_selected", lang, { n: String(selected.size) }) },
            ]}
          />
          {mode === "selected" && (
            <>
              <Field label={bt("search", lang)} value={query} onChange={(event) => setQuery(event.target.value)} />
              {clients.data?.results
                .filter((client) => client.has_telegram && !client.is_blocked)
                .map((client) => (
                  <label key={client.id} className="toggle">
                    <span>{client.name}</span>
                    <input type="checkbox" checked={selected.has(client.id)} onChange={() => toggle(client.id)} />
                    <span className="toggle__track" aria-hidden="true" />
                  </label>
                ))}
              <div className="hint">{bt("broadcast_only_telegram", lang)}</div>
            </>
          )}
          {error !== null && <Notice>{describeError(error, lang)}</Notice>}
          <button type="button" className="button" disabled={!canSend} onClick={send}>
            {busy ? bt("sending", lang) : bt("broadcast_send", lang)}
          </button>
        </div>

        {info.data && info.data.recent.length > 0 && <h2 className="section-title">{bt("broadcast_recent", lang)}</h2>}
        {info.data?.recent.map((item) => (
          <div key={item.id} className="card">
            <div className="hint">
              {dayTitle(dayOf(item.created_at, tz), lang, todayIn(tz))} · {bt("broadcast_recipients", lang, { n: String(item.recipients) })}
            </div>
            <div style={{ whiteSpace: "pre-wrap" }}>{item.text}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
