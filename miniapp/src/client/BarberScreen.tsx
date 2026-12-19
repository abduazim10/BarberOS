import { useEffect } from "react";

import { t } from "../i18n";
import { openExternalLink, showBackButton } from "../telegram";
import { Stars, formatRating } from "../reviews";
import type { BarberCard, Language } from "../types";
import { BrandMark, Footer, LanguageSwitch, PoleIcon } from "../ui";

interface Props {
  barber: BarberCard;
  lang: Language;
  onLanguage: (lang: Language) => void;
  onBack?: () => void;
  onBook: () => void;
  onMyAppointments: () => void;
}

/** Первый экран клиента: кто мастер, где он работает, кнопка «Записаться». */
export function BarberScreen({ barber, lang, onLanguage, onBack, onBook, onMyAppointments }: Props) {
  useEffect(() => (onBack ? showBackButton(onBack) : undefined), [onBack]);
  const hasMap = barber.latitude !== null && barber.longitude !== null;
  const mapUrl = `https://yandex.uz/maps/?pt=${barber.longitude},${barber.latitude}&z=17&l=map`;

  return (
    <div className="screen">
      <div className="topbar">
        <div className="brand">
          <BrandMark />
          <span className="brand__word">
            Barber<b>OS</b>
          </span>
        </div>
        <div className="brand">
          <LanguageSwitch lang={lang} onChange={onLanguage} />
          <button type="button" className="pill-button" onClick={onMyAppointments}>
            {t("my_appointments", lang)}
          </button>
        </div>
      </div>

      <div className="content">
        {barber.photos.length > 0 ? (
          <img className="photo" src={barber.photos[0]} alt={barber.display_name} />
        ) : (
          <div className="photo photo--placeholder" aria-hidden="true">
            <PoleIcon />
          </div>
        )}

        <div>
          <h1 className="title">{barber.display_name}</h1>
          {barber.rating?.average && (
            <div className="rating-inline">
              {formatRating(barber.rating.average)}
              <Stars value={Number(barber.rating.average)} />
              <span className="hint">{t("ratings_count", lang, { n: String(barber.rating.count) })}</span>
            </div>
          )}
          {barber.description && <p className="muted">{barber.description}</p>}
        </div>

        {(barber.address || barber.place_description || hasMap) && (
          <div className="card">
            {barber.address && <div style={{ fontSize: 15, fontWeight: 700 }}>{barber.address}</div>}
            {barber.place_description && <div className="muted">{barber.place_description}</div>}
            {hasMap && (
              <button type="button" className="button button--secondary button--small" onClick={() => openExternalLink(mapUrl)}>
                {t("open_map", lang)}
              </button>
            )}
          </div>
        )}

        <p className="hint">{t("rules_hint", lang)}</p>
      </div>

      <Footer>
        <button type="button" className="button" onClick={onBook} disabled={barber.services.length === 0}>
          {barber.services.length === 0 ? t("no_services", lang) : t("book", lang)}
        </button>
      </Footer>
    </div>
  );
}
