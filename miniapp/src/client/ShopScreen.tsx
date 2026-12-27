import { useEffect, useState } from "react";

import { ApiError, api } from "../api";
import { formatPrice } from "../format";
import { errorText, t } from "../i18n";
import { formatRating } from "../reviews";
import { useTheme } from "../theme";
import type { Language, ShopCard } from "../types";
import { Hero, Message, Rating, Skeleton } from "../ui";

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

  useTheme(shop?.theme);

  if (error) return <Message text={error.status === 404 ? t("shop_not_found", lang) : errorText(error.code, error.message, lang)} />;
  if (!shop) return <Skeleton />;

  return (
    <div className="screen screen--hero screen--no-footer">
      <Hero photo={shop.photo} name={shop.display_name} lang={lang} onLanguage={onLanguage} />

      <div className="content">
        <div className="intro">
          <h1 className="title">{shop.display_name}</h1>
          {shop.address && <p className="muted">{shop.address}</p>}
          {shop.description && <p className="muted">{shop.description}</p>}
        </div>

        <h2 className="day-title">{t("choose_barber", lang)}</h2>
        {shop.barbers.length === 0 && <p className="hint">{t("no_barbers", lang)}</p>}
        <div className="masters">
          {shop.barbers.map((barber) => (
            <button key={barber.slug} type="button" className="master" onClick={() => onPick(barber.slug)}>
              {barber.photo ? (
                <img className="master__photo" src={barber.photo} alt="" />
              ) : (
                <span className="master__photo master__photo--empty" aria-hidden="true">
                  {barber.display_name.slice(0, 1).toUpperCase()}
                </span>
              )}
              <span className="master__text">
                <span className="master__name">{barber.display_name}</span>
                {barber.rating?.average && <Rating value={formatRating(barber.rating.average)} />}
                <span className="muted">{t("price_from", lang, { value: formatPrice(barber.from_price, lang) })}</span>
                {barber.free_slots < BUSY_SLOTS && <span className="hint">{t("barber_busy", lang)}</span>}
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
