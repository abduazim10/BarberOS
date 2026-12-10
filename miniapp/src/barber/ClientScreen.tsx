import { useEffect, useState } from "react";

import { dayOf, dayTitle, formatPrice, timeOf, todayIn } from "../format";
import { openExternalLink } from "../telegram";
import type { Language } from "../types";
import { ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { BarberAppointment, BarberClient } from "./types";
import { BarberStatusChip, Notice, TextArea } from "./ui";

interface Props {
  clientId: string;
  tz: string;
  lang: Language;
  onBack: () => void;
  onOpenAppointment: (appointment: BarberAppointment) => void;
  onBook: (client: BarberClient) => void;
}

/** Карточка клиента: история, сумма, заметки, блокировка, ссылка привязки к Telegram (раздел 3.9). */
export function ClientScreen({ clientId, tz, lang, onBack, onOpenAppointment, onBook }: Props) {
  const card = useLoad(() => barberApi.client(clientId), [clientId]);
  const history = useLoad(() => barberApi.clientHistory(clientId), [clientId]);
  const [client, setClient] = useState<BarberClient | null>(null);
  const [notes, setNotes] = useState("");
  const [link, setLink] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (card.data) {
      setClient(card.data);
      setNotes(card.data.notes);
    }
  }, [card.data]);

  async function run(action: () => Promise<void>) {
    setError(null);
    setMessage("");
    try {
      await action();
    } catch (caught) {
      setError(caught);
    }
  }

  if (!client) {
    return (
      <div className="screen screen--no-footer">
        <ScreenHeader title={bt("field_client", lang)} onBack={onBack} />
        {card.error ? <div className="content"><Notice>{describeError(card.error, lang)}</Notice></div> : <Skeleton />}
      </div>
    );
  }

  const shareLink = (url: string) =>
    openExternalLink(`https://t.me/share/url?url=${encodeURIComponent(url)}`);

  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={client.name} subtitle={client.phone || undefined} onBack={onBack} />
      <div className="content">
        <div className="tags">
          <span className="tag">{bt(client.has_telegram ? "badge_telegram" : "badge_no_telegram", lang)}</span>
          {client.is_blocked && <span className="chip chip--cancelled">{bt("badge_blocked", lang)}</span>}
        </div>

        {history.data && (
          <div className="card rows">
            <div className="row">
              <span className="row__label">{bt("visits", lang)}</span>
              <span className="row__value">{history.data.visits}</span>
            </div>
            <div className="row">
              <span className="row__label">{bt("no_shows", lang)}</span>
              <span className="row__value">{history.data.no_shows}</span>
            </div>
            <div className="row">
              <span className="row__label">{bt("total_spent", lang)}</span>
              <span className="row__value">{formatPrice(history.data.total_spent, lang)}</span>
            </div>
          </div>
        )}

        <button type="button" className="button button--small" disabled={client.is_blocked} onClick={() => onBook(client)}>
          {bt("new_appointment", lang)}
        </button>

        <TextArea label={bt("notes", lang)} value={notes} maxLength={2000} onChange={setNotes} />
        {notes !== client.notes && (
          <button
            type="button"
            className="button button--small button--secondary"
            onClick={() =>
              run(async () => {
                setClient(await barberApi.updateClient(client.id, { notes }));
                setMessage(bt("saved", lang));
              })
            }
          >
            {bt("save", lang)}
          </button>
        )}

        {!client.has_telegram && (
          <div className="card">
            <div style={{ fontWeight: 700 }}>{bt("link_title", lang)}</div>
            <div className="hint">{bt("link_hint", lang)}</div>
            {link ? (
              <>
                <div className="link-box">{link}</div>
                <div className="actions">
                  <button type="button" className="button button--small" onClick={() => shareLink(link)}>
                    {bt("share", lang)}
                  </button>
                  <button
                    type="button"
                    className="button button--small button--secondary"
                    onClick={() => run(async () => {
                      await navigator.clipboard.writeText(link);
                      setMessage(bt("copied", lang));
                    })}
                  >
                    {bt("copy", lang)}
                  </button>
                </div>
              </>
            ) : (
              <button
                type="button"
                className="button button--small button--secondary"
                onClick={() => run(async () => {
                  const issued = await barberApi.clientLink(client.id);
                  setLink(issued.url ?? issued.start_payload);
                })}
              >
                {bt("get_link", lang)}
              </button>
            )}
          </div>
        )}

        <div className="actions">
          <button
            type="button"
            className={`button button--small ${client.is_blocked ? "button--secondary" : "button--outline-danger"}`}
            onClick={() => run(async () => setClient(await barberApi.setClientBlocked(client.id, !client.is_blocked)))}
          >
            {bt(client.is_blocked ? "unblock" : "block", lang)}
          </button>
          {client.has_telegram && (
            <button
              type="button"
              className="button button--small button--secondary"
              onClick={() => run(async () => setClient(await barberApi.unlinkClient(client.id)))}
            >
              {bt("unlink", lang)}
            </button>
          )}
        </div>
        <div className="hint">{bt("block_hint", lang)}</div>
        {message && <Notice tone="info">{message}</Notice>}
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}

        <h2 className="section-title">{bt("history", lang)}</h2>
        {history.data && history.data.appointments.length === 0 && <div className="hint">{bt("no_history", lang)}</div>}
        {history.data?.appointments.map((item) => (
          <button key={item.id} type="button" className="list-row" onClick={() => onOpenAppointment(item)}>
            <span className="list-row__main">
              <span className="list-row__title">
                {dayTitle(dayOf(item.start_at, tz), lang, todayIn(tz))} · {timeOf(item.start_at, tz)}
              </span>
              <span className="list-row__sub">
                {item.service_name} · {formatPrice(item.price, lang)}
              </span>
            </span>
            <BarberStatusChip appointment={item} lang={lang} />
          </button>
        ))}
      </div>
    </div>
  );
}
