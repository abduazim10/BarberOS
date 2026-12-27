import { useEffect } from "react";

import { formatPrice } from "../format";
import { t } from "../i18n";
import { Icon } from "../icons";
import { formatRating } from "../reviews";
import { openExternalLink, showBackButton } from "../telegram";
import type { BarberCard, Language, Service } from "../types";
import { Footer, Hero, Rating } from "../ui";

interface Props {
  barber: BarberCard;
  lang: Language;
  onLanguage: (lang: Language) => void;
  onBack?: () => void;
  onBook: () => void;
  /** Услуга выбрана прямо на странице мастера — сразу к времени. */
  onPickService: (service: Service) => void;
  onMyAppointments: () => void;
}

const MAX_TILES = 6;

/** Первый экран клиента: кто мастер, где он работает, кнопка «Записаться». */
export function BarberScreen({ barber, lang, onLanguage, onBack, onBook, onPickService, onMyAppointments }: Props) {
  useEffect(() => (onBack ? showBackButton(onBack) : undefined), [onBack]);
  const hasMap = barber.latitude !== null && barber.longitude !== null;
  const mapUrl = `https://yandex.uz/maps/?pt=${barber.longitude},${barber.latitude}&z=17&l=map`;
  const tiles = barber.theme === "day" ? barber.services.filter((service) => service.photo).slice(0, MAX_TILES) : [];
  const works = barber.photos.slice(1);
  const place = (
    <>
      <Icon name="pin" />
      <span className="place__text">
        {barber.address && <span className="place__address">{barber.address}</span>}
        {barber.place_description && <span className="muted">{barber.place_description}</span>}
        {!barber.address && !barber.place_description && t("open_map", lang)}
      </span>
      {hasMap && <Icon name="right" size={20} />}
    </>
  );

  return (
    <div className="screen screen--hero">
      <Hero photo={barber.photos[0]} name={barber.display_name} lang={lang} onLanguage={onLanguage}>
        <button type="button" className="hero-button" onClick={onMyAppointments}>
          {t("my_appointments", lang)}
        </button>
      </Hero>

      <div className="content">
        <div className="intro">
          <h1 className="title">{barber.display_name}</h1>
          {barber.rating?.average && (
            <Rating value={formatRating(barber.rating.average)}>{t("ratings_count", lang, { n: String(barber.rating.count) })}</Rating>
          )}
          {barber.description && <p className="muted">{barber.description}</p>}
        </div>

        {(barber.address || barber.place_description || hasMap) &&
          (hasMap ? (
            <button type="button" className="place" aria-label={`${t("open_map", lang)}: ${barber.address}`} onClick={() => openExternalLink(mapUrl)}>
              {place}
            </button>
          ) : (
            <div className="place">{place}</div>
          ))}

        {tiles.length > 0 && (
          <div className="strip">
            {tiles.map((service) => (
              <button key={service.id} type="button" className="tile" onClick={() => onPickService(service)}>
                <span className="tile__name">{service.name}</span>
                <span className="tile__price">{formatPrice(service.price, lang)}</span>
                <img src={service.photo ?? ""} alt="" loading="lazy" />
              </button>
            ))}
          </div>
        )}

        {works.length > 0 && (
          <div className="strip">
            {works.map((url) => (
              <img key={url} className="work" src={url} alt="" loading="lazy" />
            ))}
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
