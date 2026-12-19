import { useEffect, useState } from "react";

import { ApiError, api } from "../api";
import { formatPrice } from "../format";
import { errorText, t } from "../i18n";
import { Stars, formatRating } from "../reviews";
import type { Language, ShopCard } from "../types";
import { BrandMark, LanguageSwitch, Message, PoleIcon, Skeleton } from "../ui";

interface Props {
  slug: string;
  lang: Language;
  onLanguage: (lang: Language) => void;
  onPick: (barberSlug: string) => void;
}

// Меньше окон на неделю — помечаем, чтобы клиент не тратил время на занятого мастера.
const BUSY_SLOTS = 3;

/** Ссылка барбершопа (3.16): список мастеров, свободнее — выше, у каждого «от X сум». */
export function ShopScreen({ slug, lang, onLanguage, onPick }: Props) {
  const [shop, setShop] = useState<ShopCard | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    api
      .shop(slug)
      .then(setShop)
      .catch((caught: unknown) => setError(caught instanceof ApiError ? caught : new ApiError(0, "error", "")));
  }, [slug]);

  if (error) return <Message text={error.status === 404 ? t("shop_not_found", lang) : errorText(error.code, error.message, lang)} />;
  if (!shop) return <Skeleton />;

  return (
    <div className="screen screen--no-footer">
      <div className="topbar">
        <div className="brand">
          <BrandMark />
          <span className="brand__word">
            Barber<b>OS</b>
          </span>
        </div>
        <LanguageSwitch lang={lang} onChange={onLanguage} />
      </div>

      <div className="content">
        <div>
          <h1 className="title">{shop.display_name}</h1>
          {shop.from_price && <div className="price">{t("price_from", lang, { value: formatPrice(shop.from_price, lang) })}</div>}
          {shop.address && <div className="muted">{shop.address}</div>}
          {shop.description && <p className="muted">{shop.description}</p>}
        </div>

        <div className="section-title">{t("choose_barber", lang)}</div>
        {shop.barbers.length === 0 && <p className="hint">{t("no_barbers", lang)}</p>}
        {shop.barbers.map((barber) => (
          <button key={barber.slug} type="button" className="service shop-barber" onClick={() => onPick(barber.slug)}>
            {barber.photo ? (
              <img className="shop-barber__photo" src={barber.photo} alt="" />
            ) : (
              <span className="shop-barber__photo photo--placeholder" aria-hidden="true">
                <PoleIcon />
              </span>
            )}
            <span className="shop-barber__body">
              <span className="service__head">
                <span className="service__name">{barber.display_name}</span>
                <span className="price">{t("price_from", lang, { value: formatPrice(barber.from_price, lang) })}</span>
              </span>
              {barber.rating?.average && (
                <span className="rating-inline">
                  {formatRating(barber.rating.average)}
                  <Stars value={Number(barber.rating.average)} />
                </span>
              )}
              {barber.free_slots < BUSY_SLOTS && <span className="hint">{t("barber_busy", lang)}</span>}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
