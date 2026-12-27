/** Список услуг: разделы («Волосы», «Ногти») и строка услуги — у клиента и в кабинете. */

import { useState, type ReactNode } from "react";

import { formatDuration, formatPrice } from "./format";
import { t } from "./i18n";
import { Icon } from "./icons";
import type { Language } from "./types";

interface ListedService {
  id: string;
  name: string;
  category: string;
  photo: string | null;
  price: string;
  duration_min: number;
}

/** Разделы в том порядке, в каком мастер расставил услуги. */
export function categoriesOf(services: { category: string }[]): string[] {
  return [...new Set(services.map((service) => service.category).filter(Boolean))];
}

export function ServiceList<S extends ListedService>({
  services,
  lang,
  onPick,
  picked,
  details,
}: {
  services: S[];
  lang: Language;
  onPick: (service: S) => void;
  /** Отмеченная услуга; undefined — нажатие сразу открывает следующий экран. */
  picked?: string | null;
  details?: (service: S) => ReactNode;
}) {
  const [category, setCategory] = useState<string | null>(null);
  const categories = categoriesOf(services);
  const active = category !== null && categories.includes(category) ? category : null;
  const shown = active === null ? services : services.filter((service) => service.category === active);
  const hasPhotos = services.some((service) => service.photo);
  return (
    <>
      {categories.length > 1 && (
        <div className="chips chips--scroll" role="group" aria-label={t("service_sections", lang)}>
          {[null, ...categories].map((item) => (
            <button key={item ?? ""} type="button" className="chip-button" aria-pressed={item === active} onClick={() => setCategory(item)}>
              {item ?? t("all_services", lang)}
            </button>
          ))}
        </div>
      )}
      <div className="services">
        {shown.map((service) => (
          <button key={service.id} type="button" className="service" aria-pressed={picked === undefined ? undefined : picked === service.id} onClick={() => onPick(service)}>
            {picked !== undefined && <span className="service__check">{picked === service.id && <Icon name="check" size={18} />}</span>}
            {hasPhotos && (
              <span className="service__photo">{service.photo ? <img src={service.photo} alt="" loading="lazy" /> : <Icon name="scissors" size={26} />}</span>
            )}
            <span className="service__main">
              <span className="service__text">
                <span className="service__name">{service.name}</span>
                {details?.(service)}
              </span>
              <span className="service__meta">
                <span className="price">{formatPrice(service.price, lang)}</span>
                <span className="service__time">{formatDuration(service.duration_min, lang)}</span>
              </span>
            </span>
          </button>
        ))}
      </div>
    </>
  );
}
