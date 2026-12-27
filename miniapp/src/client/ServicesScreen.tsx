import { useState } from "react";

import { formatPrice } from "../format";
import { t } from "../i18n";
import { ServiceList } from "../services";
import type { BarberCard, Language, Service } from "../types";
import { Footer, ScreenHeader } from "../ui";

interface Props {
  barber: BarberCard;
  lang: Language;
  onBack: () => void;
  onPick: (service: Service) => void;
}

export function ServicesScreen({ barber, lang, onBack, onPick }: Props) {
  const [picked, setPicked] = useState<Service | null>(null);
  // «Рассвет»: услуга сначала отмечается, дальше ведёт кнопка. В остальных видах нажатие сразу ведёт к времени.
  const marks = barber.theme === "dawn";
  return (
    <div className={marks ? "screen" : "screen screen--no-footer"}>
      <ScreenHeader title={t("choose_service", lang)} subtitle={barber.display_name} onBack={onBack} />
      <div className="content">
        <ServiceList
          services={barber.services}
          lang={lang}
          onPick={marks ? setPicked : onPick}
          picked={marks ? (picked?.id ?? null) : undefined}
          details={(service) => (
            <>
              {service.description && <span className="service__desc">{service.description}</span>}
              {service.sale_price && <span className="tag tag--prepay">{t("sale_today", lang, { price: formatPrice(service.sale_price, lang) })}</span>}
              {service.prepayment_amount && (
                <span className="tag tag--prepay">{t("prepayment_badge", lang, { value: formatPrice(service.prepayment_amount, lang) })}</span>
              )}
            </>
          )}
        />
      </div>
      {marks && (
        <Footer>
          <button type="button" className="button" disabled={!picked} onClick={() => picked && onPick(picked)}>
            {t(picked ? "choose_time" : "choose_service", lang)}
          </button>
        </Footer>
      )}
    </div>
  );
}
