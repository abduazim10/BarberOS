import { useState } from "react";

import { openExternalLink } from "../telegram";
import type { Language } from "../types";
import { LanguageSwitch } from "../ui";
import { bt } from "./texts";
import type { Profile } from "./types";
import { Notice } from "./ui";

type Screen = "profile" | "theme" | "schedule" | "timeOff" | "promos" | "rules" | "reviews" | "shop";

interface Props {
  profile: Profile;
  lang: Language;
  onLanguage: (lang: Language) => void;
  onOpen: (screen: Screen) => void;
  /** Владелец шопа в кабинете мастера (D56): только график и выходные. */
  acting?: boolean;
}

/** Ссылка с кнопками «Поделиться» и «Скопировать». */
function LinkShare({ title, hint, link, inactive, lang }: { title: string; hint?: string; link: string; inactive: boolean; lang: Language }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="card">
      <div style={{ fontWeight: 700 }}>{title}</div>
      {hint && <div className="hint">{hint}</div>}
      <div className="link-box">{link}</div>
      {inactive && <div className="hint">{bt("link_after_activation", lang)}</div>}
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

/** Вкладка «Ещё»: ссылка для клиентов и настройки кабинета. */
export function MoreTab({ profile, lang, onLanguage, onOpen, acting = false }: Props) {
  const link = acting ? null : profile.client_link;
  type Item = { screen: Screen; label: "profile" | "interface" | "schedule" | "time_off" | "promos" | "booking_rules" | "reviews" | "shop" };
  const actingItems: Item[] = [
    { screen: "schedule", label: "schedule" },
    { screen: "timeOff", label: "time_off" },
    { screen: "promos", label: "promos" },
  ];
  const items: Item[] = acting ? actingItems : [
    ...(profile.is_shop_owner ? [{ screen: "shop" as const, label: "shop" as const }] : []),
    { screen: "profile", label: "profile" },
    { screen: "theme", label: "interface" },
    { screen: "schedule", label: "schedule" },
    { screen: "timeOff", label: "time_off" },
    { screen: "promos", label: "promos" },
    { screen: "rules", label: "booking_rules" },
    { screen: "reviews", label: "reviews" },
  ];

  return (
    <div className="content">
      <div className="nav-row">
        <div>
          <div className="nav-row__title">{profile.display_name}</div>
          <div className="hint">@{profile.slug}</div>
        </div>
        {!acting && <LanguageSwitch lang={lang} onChange={onLanguage} />}
      </div>

      {link && <LinkShare title={bt("your_link", lang)} link={link} inactive={profile.status !== "active"} lang={lang} />}
      {!acting && (
        // Сайт и Mini App открываются с одного адреса, поэтому страница барбера — <адрес>/<имя ссылки>.
        <LinkShare
          title={bt("your_site_link", lang)}
          hint={bt("your_site_link_hint", lang)}
          link={`${window.location.origin}/${profile.slug}`}
          inactive={profile.status !== "active"}
          lang={lang}
        />
      )}
      {!acting && profile.status === "pending_activation" && <Notice tone="info">{bt("pending_notice", lang)}</Notice>}
      {!acting && profile.plan?.has_prepayment && !profile.card_number && <Notice>{bt("no_card_warning", lang)}</Notice>}

      {items.map(({ screen, label }) => (
        <button key={screen} type="button" className="list-row" onClick={() => onOpen(screen)}>
          <span className="list-row__title">{bt(label, lang)}</span>
          <span aria-hidden="true">›</span>
        </button>
      ))}
    </div>
  );
}
