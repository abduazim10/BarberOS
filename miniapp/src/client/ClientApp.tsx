/**
 * Режим клиента: карточка барбера → услуга → время → подтверждение → готово; «Мои записи».
 * Открывается кнопкой «Записаться» в боте: ?mode=client&barber=<slug>.
 */

import { useCallback, useEffect, useReducer, useState } from "react";

import { ApiError, api } from "../api";
import { errorText, t } from "../i18n";
import { useScreenDirection } from "../motion";
import { useTheme } from "../theme";
import type { BarberCard, Language, MyAppointment } from "../types";
import { Message, Skeleton } from "../ui";
import { BarberScreen } from "./BarberScreen";
import { ConfirmScreen } from "./ConfirmScreen";
import { DoneScreen } from "./DoneScreen";
import { MyAppointmentsScreen } from "./MyAppointmentsScreen";
import { PayScreen } from "./PayScreen";
import { navigate, serviceOfAppointment, type Step } from "./navigation";
import { ServicesScreen } from "./ServicesScreen";
import { TimeScreen } from "./TimeScreen";

interface Props {
  slug: string | null;
  lang: Language;
  onLanguage: (lang: Language) => void;
  /** Вернуться к списку мастеров барбершопа (кнопка «Назад» на карточке мастера). */
  onExit?: () => void;
}

export function ClientApp({ slug, lang, onLanguage, onExit }: Props) {
  const home: Step = slug ? { name: "barber" } : { name: "my" };
  const [stack, dispatch] = useReducer(navigate, [home]);
  const step = stack[stack.length - 1];
  const back = useCallback(() => dispatch({ type: "back" }), []);
  useScreenDirection(stack.map((item) => item.name));

  // Карточки барберов по slug: своя страница и карточки барберов из «Моих записей» (для переноса).
  const [cards, setCards] = useState<Record<string, BarberCard>>({});
  const [cardError, setCardError] = useState<ApiError | null>(null);

  const ensureCard = useCallback(
    async (wanted: string): Promise<BarberCard | null> => {
      if (cards[wanted]) return cards[wanted];
      try {
        const card = await api.barber(wanted);
        setCards((current) => ({ ...current, [wanted]: card }));
        return card;
      } catch (caught) {
        setCardError(caught instanceof ApiError ? caught : new ApiError(0, "error", ""));
        return null;
      }
    },
    [cards],
  );

  // Своя карточка загружается сразу при открытии.
  useEffect(() => {
    if (slug) void ensureCard(slug);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  async function startReschedule(appointment: MyAppointment) {
    const card = await ensureCard(appointment.barber.slug);
    if (card) dispatch({ type: "open", step: { name: "time", service: serviceOfAppointment(appointment), reschedule: appointment } });
  }

  // Карточка барбера, с которым сейчас идёт запись или перенос.
  const activeSlug = "reschedule" in step && step.reschedule ? step.reschedule.barber.slug : slug;
  const barber = activeSlug ? cards[activeSlug] : undefined;
  useTheme(barber?.theme);

  if (cardError) {
    const text = cardError.status === 404 ? t("barber_not_found", lang) : errorText(cardError.code, cardError.message, lang);
    return <Message text={text} />;
  }

  switch (step.name) {
    case "barber":
      if (!barber) return <Skeleton />;
      return (
        <BarberScreen
          barber={barber}
          lang={lang}
          onLanguage={onLanguage}
          onBack={onExit}
          onBook={() => dispatch({ type: "open", step: { name: "services" } })}
          onPickService={(service) => dispatch({ type: "open", step: { name: "time", service } })}
          onMyAppointments={() => dispatch({ type: "open", step: { name: "my" } })}
        />
      );
    case "services":
      if (!barber) return <Skeleton />;
      return (
        <ServicesScreen
          barber={barber}
          lang={lang}
          onBack={back}
          onPick={(service) => dispatch({ type: "open", step: { name: "time", service } })}
        />
      );
    case "time":
      if (!barber) return <Skeleton />;
      return (
        <TimeScreen
          barber={barber}
          service={step.service}
          reschedule={step.reschedule}
          lang={lang}
          onBack={back}
          onPick={(start) =>
            dispatch({ type: "open", step: { name: "confirm", service: step.service, start, reschedule: step.reschedule } })
          }
        />
      );
    case "confirm":
      if (!barber) return <Skeleton />;
      return (
        <ConfirmScreen
          barber={barber}
          service={step.service}
          start={step.start}
          reschedule={step.reschedule}
          lang={lang}
          onBack={back}
          onDone={(appointment) =>
            dispatch({
              type: "reset",
              // С предоплатой сразу показываем реквизиты; без неё — «Вы записаны».
              step:
                appointment.status === "awaiting_payment"
                  ? { name: "pay", appointment }
                  : { name: "done", appointment, rescheduled: Boolean(step.reschedule) },
            })
          }
        />
      );
    case "done":
      return (
        <DoneScreen
          appointment={step.appointment}
          rescheduled={step.rescheduled}
          lang={lang}
          onMyAppointments={() => dispatch({ type: "reset", step: { name: "my" } })}
          onHome={() => dispatch({ type: "reset", step: home })}
        />
      );
    case "pay":
      return <PayScreen appointment={step.appointment} lang={lang} onBack={stack.length > 1 ? back : undefined} />;
    case "my":
      return (
        <MyAppointmentsScreen
          lang={lang}
          onBack={stack.length > 1 ? back : slug ? () => dispatch({ type: "reset", step: home }) : undefined}
          onReschedule={startReschedule}
          onPay={(appointment) => dispatch({ type: "open", step: { name: "pay", appointment } })}
        />
      );
  }
}
