import { formatDuration, formatPrice } from "../format";
import { t } from "../i18n";
import type { BarberCard, Language, Service } from "../types";
import { ScreenHeader } from "../ui";

interface Props {
  barber: BarberCard;
  lang: Language;
  onBack: () => void;
  onPick: (service: Service) => void;
}

export function ServicesScreen({ barber, lang, onBack, onPick }: Props) {
  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={t("choose_service", lang)} subtitle={barber.display_name} onBack={onBack} />
      <div className="content">
        {barber.services.map((service) => (
          <button key={service.id} type="button" className="service" onClick={() => onPick(service)}>
            <span className="service__head">
              <span className="service__name">{service.name}</span>
              <span className="price">{formatPrice(service.price, lang)}</span>
            </span>
            {service.description && <span className="muted">{service.description}</span>}
            <span className="tags">
              <span className="tag">{formatDuration(service.duration_min, lang)}</span>
              {service.sale_price && <span className="tag tag--prepay">{t("sale_today", lang, { price: formatPrice(service.sale_price, lang) })}</span>}
              {service.prepayment_amount && (
                <span className="tag tag--prepay">
                  {t("prepayment_badge", lang, { value: formatPrice(service.prepayment_amount, lang) })}
                </span>
              )}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
