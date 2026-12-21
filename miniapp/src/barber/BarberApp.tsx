/**
 * Кабинет барбера (раздел 3.9). Открывается кнопкой «Мой кабинет» в боте: ?mode=barber.
 * Вкладки: календарь, клиенты, финансы, услуги, «ещё» (профиль, график, выходные, правила записи).
 * Финансы и аналитика — вкладка «Финансы» (раздел 5).
 */

import { useCallback, useEffect, useReducer, useState } from "react";

import { newIdempotencyKey, setActingBarber } from "../api";
import { formatDuration, formatPrice } from "../format";
import { useScreenDirection } from "../motion";
import type { Language } from "../types";
import { BrandMark, Message, ScreenHeader, Skeleton } from "../ui";
import { useLoad } from "../useLoad";
import { AppointmentScreen } from "./AppointmentScreen";
import { BroadcastScreen } from "./BroadcastScreen";
import { barberApi } from "./api";
import { CalendarTab } from "./CalendarTab";
import { ClientScreen } from "./ClientScreen";
import { ClientList, ExportButton, NewClientForm } from "./ClientsTab";
import { describeError } from "./errors";
import { ExpenseForm } from "./ExpenseForm";
import { FinanceTab } from "./FinanceTab";
import { MoreTab } from "./MoreTab";
import { barberNavigate, type BarberStep } from "./navigation";
import { ProfileScreen } from "./ProfileScreen";
import { PromosScreen } from "./PromosScreen";
import { ServiceForm, ServicesTab } from "./ServicesTab";
import { ShopScreen } from "./ShopScreen";
import { BookingRulesScreen, ReviewsScreen, ScheduleScreen, TimeOffScreen } from "./SettingsScreens";
import { bt } from "./texts";
import { TimePicker } from "./TimePicker";
import type { BarberAppointment, BarberService, Profile } from "./types";
import { Notice, TabBar, type Tab } from "./ui";

interface Props {
  lang: Language;
  onLanguage: (lang: Language) => void;
  /** Владелец шопа открыл кабинет своего мастера (D56): только записи, услуги, график, выходные. */
  acting?: { name: string; onExit: () => void };
}

const ACTING_TABS: Tab[] = ["calendar", "services", "more"];

/** Кабинет мастера глазами владельца шопа: все запросы идут с заголовком X-Shop-Barber. */
function ManageBarber({ workspaceId, name, lang, onLanguage, onExit }: { workspaceId: string; name: string; onExit: () => void } & Omit<Props, "acting">) {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setActingBarber(workspaceId);
    setReady(true);
    return () => setActingBarber(null);
  }, [workspaceId]);
  return ready ? <BarberApp lang={lang} onLanguage={onLanguage} acting={{ name, onExit }} /> : <Skeleton />;
}

export function BarberApp({ lang, onLanguage, acting }: Props) {
  const profileLoad = useLoad(() => barberApi.profile(), []);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [tab, setTab] = useState<Tab>("calendar");
  const [stack, dispatch] = useReducer(barberNavigate, [{ name: "tabs" } as BarberStep]);
  // Меняется после любого изменения данных — вкладки перечитывают свои списки.
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);
  const back = useCallback(() => dispatch({ type: "back" }), []);
  // После сохранения или отправки — на главную кабинета (календарь) с коротким подтверждением.
  const [flash, setFlash] = useState<string | null>(null);
  const finish = useCallback((message: string) => {
    setFlash(message);
    setTab("calendar");
    dispatch({ type: "home" });
  }, []);
  useEffect(() => {
    if (!flash) return;
    const timer = window.setTimeout(() => setFlash(null), 4000);
    return () => window.clearTimeout(timer);
  }, [flash]);
  const open = (step: BarberStep) => dispatch({ type: "open", step });
  useScreenDirection(stack.map((item) => item.name));

  const current = profile ?? profileLoad.data;
  if (profileLoad.error) {
    const stopped = profileLoad.error.code === "subscription_stopped";
    return <Message text={stopped ? bt("stopped_notice", lang) : describeError(profileLoad.error, lang)} />;
  }
  if (!current) return <Skeleton />;
  const tz = current.timezone;
  const step = stack[stack.length - 1];

  switch (step.name) {
    case "appointment":
      return (
        <AppointmentScreen
          appointment={step.appointment}
          tz={tz}
          lang={lang}
          onBack={back}
          onChanged={(updated) => {
            refresh();
            back();
            open({ name: "appointment", appointment: updated });
          }}
          onReschedule={(appointment) => open({ name: "reschedule", appointment })}
          onOpenClient={(clientId) => open({ name: "client", clientId })}
        />
      );
    case "reschedule":
      return (
        <TimePicker
          title={bt("reschedule", lang)}
          subtitle={`${step.appointment.client.name} · ${step.appointment.service_name}`}
          serviceId={step.appointment.service_id}
          durationMin={step.appointment.duration_min}
          tz={tz}
          lang={lang}
          submitLabel={bt("move_here", lang)}
          onBack={back}
          onSubmit={async (startIso) => {
            const updated = await barberApi.reschedule(step.appointment.id, startIso);
            refresh();
            dispatch({ type: "home" });
            open({ name: "appointment", appointment: updated });
          }}
        />
      );
    case "pickClient":
      return (
        <div className="screen screen--no-footer">
          <ScreenHeader title={bt("pick_client", lang)} onBack={back} />
          <div className="content">
            <NewClientForm lang={lang} onCreated={(client) => open({ name: "pickService", client })} />
            <ClientList lang={lang} refreshKey={refreshKey} onPick={(client) => open({ name: "pickService", client })} />
          </div>
        </div>
      );
    case "pickService":
      return <PickService lang={lang} clientName={step.client.name} onBack={back} onPick={(service) => open({ name: "pickTime", client: step.client, service })} />;
    case "pickTime":
      return (
        <NewAppointmentTime
          key={`${step.client.id}:${step.service.id}`}
          lang={lang}
          tz={tz}
          step={step}
          onBack={back}
          onBooked={(appointment) => {
            refresh();
            setTab("calendar");
            dispatch({ type: "home" });
            open({ name: "appointment", appointment });
          }}
        />
      );
    case "client":
      return (
        <ClientScreen
          clientId={step.clientId}
          tz={tz}
          lang={lang}
          onBack={() => {
            refresh();
            back();
          }}
          onOpenAppointment={(appointment) => open({ name: "appointment", appointment })}
          onBook={(client) => open({ name: "pickService", client })}
        />
      );
    case "service":
      return (
        <ServiceForm
          service={step.service}
          lang={lang}
          prepaymentAvailable={Boolean(current.plan?.has_prepayment)}
          onBack={back}
          onSaved={() => {
            refresh();
            back();
          }}
        />
      );
    case "schedule":
      return (
        <ScheduleScreen
          lang={lang}
          onBack={back}
          onSaved={() => finish(bt("done_schedule", lang))}
        />
      );
    case "timeOff":
      return <TimeOffScreen tz={tz} lang={lang} onBack={back} onDone={() => finish(bt("done_time_off", lang))} />;
    case "promos":
      return <PromosScreen tz={tz} lang={lang} onBack={back} onDone={() => finish(bt("done_promo", lang))} />;
    case "broadcast":
      return <BroadcastScreen tz={tz} lang={lang} onBack={back} onDone={(n) => finish(bt("broadcast_sent", lang, { n: String(n) }))} />;
    case "rules":
      return <BookingRulesScreen lang={lang} onBack={back} onDone={() => finish(bt("done_rules", lang))} />;
    case "reviews":
      return <ReviewsScreen tz={tz} lang={lang} onBack={back} />;
    case "expense":
      return (
        <ExpenseForm
          tz={tz}
          lang={lang}
          onBack={back}
          onSaved={() => {
            refresh();
            back();
          }}
        />
      );
    case "shop":
      return (
        <ShopScreen
          tz={tz}
          lang={lang}
          refreshKey={refreshKey}
          onBack={back}
          onAddExpense={() => open({ name: "shopExpense" })}
          onDone={() => finish(bt("done_shop", lang))}
          onManage={(barber) => open({ name: "manageBarber", workspaceId: barber.workspace_id, displayName: barber.display_name })}
        />
      );
    case "manageBarber":
      return <ManageBarber workspaceId={step.workspaceId} name={step.displayName} lang={lang} onLanguage={onLanguage} onExit={back} />;
    case "shopExpense":
      return (
        <ExpenseForm
          tz={tz}
          lang={lang}
          shop
          onBack={back}
          onSaved={() => {
            refresh();
            back();
          }}
        />
      );
    case "profile":
      return (
        <ProfileScreen
          profile={current}
          lang={lang}
          onBack={back}
          onSaved={(updated) => {
            setProfile(updated);
            finish(bt("done_profile", lang));
          }}
        />
      );
    case "tabs":
      return (
        <div className="screen screen--tabs">
          <header className="topbar">
            <div className="brand">
              <BrandMark />
              <span className="topbar__title">{acting ? acting.name : bt(`tab_${tab}`, lang)}</span>
            </div>
            {acting && (
              <button type="button" className="button button--small button--secondary" onClick={acting.onExit}>
                {bt("acting_exit", lang)}
              </button>
            )}
          </header>
          {acting && <div className="hint" style={{ padding: "0 16px" }}>{bt("acting_banner", lang, { name: acting.name })}</div>}
          {flash && (
            <div style={{ padding: "0 16px" }} role="status">
              <Notice tone="info">{flash}</Notice>
            </div>
          )}
          {tab === "calendar" && (
            <CalendarTab tz={tz} lang={lang} refreshKey={refreshKey} onOpen={(appointment) => open({ name: "appointment", appointment })} onNew={() => open({ name: "pickClient" })} />
          )}
          {tab === "clients" && (
            <div className="content">
              <div className="actions">
                <button type="button" className="button button--small button--secondary" onClick={() => open({ name: "broadcast" })}>
                  {bt("broadcast", lang)}
                </button>
              </div>
              <ExportButton lang={lang} run={barberApi.exportClients} />
              <ClientList lang={lang} refreshKey={refreshKey} onPick={(client) => open({ name: "client", clientId: client.id })} />
            </div>
          )}
          {tab === "finance" && <FinanceTab tz={tz} lang={lang} refreshKey={refreshKey} onAddExpense={() => open({ name: "expense" })} />}
          {tab === "services" && <ServicesTab lang={lang} refreshKey={refreshKey} onOpen={(service) => open({ name: "service", service })} />}
          {tab === "more" && <MoreTab profile={current} lang={lang} onLanguage={onLanguage} onOpen={(name) => open({ name })} acting={Boolean(acting)} />}
          <TabBar active={tab} lang={lang} onChange={setTab} only={acting ? ACTING_TABS : undefined} />
        </div>
      );
  }
}

function PickService({ lang, clientName, onBack, onPick }: { lang: Language; clientName: string; onBack: () => void; onPick: (service: BarberService) => void }) {
  const { data, error } = useLoad(() => barberApi.services(), []);
  const available = data?.filter((service) => service.is_active) ?? [];
  return (
    <div className="screen screen--no-footer">
      <ScreenHeader title={bt("pick_service", lang)} subtitle={clientName} onBack={onBack} />
      <div className="content">
        {error && <Notice>{describeError(error, lang)}</Notice>}
        {!data && !error && <Skeleton />}
        {data && available.length === 0 && <div className="empty">{bt("no_services", lang)}</div>}
        {available.map((service) => (
          <button key={service.id} type="button" className="service" onClick={() => onPick(service)}>
            <span className="service__head">
              <span className="service__name">{service.name}</span>
              <span className="price">{formatPrice(service.price, lang)}</span>
            </span>
            <span className="tags">
              <span className="tag">{formatDuration(service.duration_min, lang)}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

function NewAppointmentTime({
  lang,
  tz,
  step,
  onBack,
  onBooked,
}: {
  lang: Language;
  tz: string;
  step: Extract<BarberStep, { name: "pickTime" }>;
  onBack: () => void;
  onBooked: (appointment: BarberAppointment) => void;
}) {
  // Один ключ на экран: повторное нажатие «Записать» не создаст вторую запись.
  const [idempotencyKey] = useState(newIdempotencyKey);
  return (
    <TimePicker
      title={bt("pick_time", lang)}
      subtitle={`${step.client.name} · ${step.service.name}`}
      serviceId={step.service.id}
      durationMin={step.service.duration_min}
      tz={tz}
      lang={lang}
      submitLabel={bt("book_client", lang)}
      onBack={onBack}
      onSubmit={async (startIso) => onBooked(await barberApi.createAppointment(step.client.id, step.service.id, startIso, idempotencyKey))}
    />
  );
}
