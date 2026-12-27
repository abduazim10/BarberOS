/**
 * Кабинет барбера (раздел 3.9). Открывается кнопкой «Мой кабинет» в боте: ?mode=barber.
 * Вкладки: календарь, клиенты, финансы, услуги, «ещё» (профиль, график, выходные, правила записи).
 * Финансы и аналитика — вкладка «Финансы» (раздел 5).
 */

import { useCallback, useEffect, useReducer, useState } from "react";

import { newIdempotencyKey, setActingBarber } from "../api";
import { useScreenDirection } from "../motion";
import { ServiceList } from "../services";
import { themesFor, useTheme, type Theme } from "../theme";
import type { Language } from "../types";
import { Message, ScreenHeader, Skeleton } from "../ui";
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
import { ThemeScreen } from "./ThemeScreen";
import { TimePicker } from "./TimePicker";
import type { BarberAppointment, BarberService, Profile } from "./types";
import { Notice, TabBar, type Tab } from "./ui";

interface Props {
  lang: Language;
  onLanguage: (lang: Language) => void;
  /** Владелец шопа открыл кабинет своего мастера (D56): только записи, услуги, график, выходные. */
  acting?: { name: string; theme: Theme; onExit: () => void };
}

const ACTING_TABS: Tab[] = ["calendar", "services", "more"];

/** Кабинет мастера глазами владельца шопа: все запросы идут с заголовком X-Shop-Barber. */
function ManageBarber({ workspaceId, name, theme, lang, onLanguage, onExit }: { workspaceId: string; name: string; theme: Theme; onExit: () => void } & Omit<Props, "acting">) {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setActingBarber(workspaceId);
    setReady(true);
    return () => setActingBarber(null);
  }, [workspaceId]);
  return ready ? <BarberApp lang={lang} onLanguage={onLanguage} acting={{ name, theme, onExit }} /> : <Skeleton />;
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
  // В кабинете своего мастера владелец остаётся в своём интерфейсе.
  const theme = acting?.theme ?? (current?.theme || themesFor(Boolean(current?.is_salon))[0]);
  useTheme(current ? theme : undefined);
  if (profileLoad.error) {
    const stopped = profileLoad.error.code === "subscription_stopped";
    return <Message text={stopped ? bt("stopped_notice", lang) : describeError(profileLoad.error, lang)} />;
  }
  if (!current) return <Skeleton />;
  if (!current.theme && !acting) return <ThemeScreen current="" isSalon={current.is_salon} lang={lang} onSaved={setProfile} />;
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
      return <ManageBarber workspaceId={step.workspaceId} name={step.displayName} theme={theme} lang={lang} onLanguage={onLanguage} onExit={back} />;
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
    case "theme":
      return (
        <ThemeScreen
          current={theme}
          isSalon={current.is_salon}
          lang={lang}
          onBack={back}
          onSaved={(updated) => {
            setProfile(updated);
            finish(bt("done_theme", lang));
          }}
        />
      );
    case "tabs":
      return (
        <div className="screen screen--tabs">
          {/* У календаря свой заголовок: день и кнопка новой записи. */}
          {(acting || tab !== "calendar") && (
            <header className="topbar topbar--tab">
              <h1 className="topbar__title">{acting ? acting.name : bt(`tab_${tab}`, lang)}</h1>
              {acting && (
                <button type="button" className="pill-button" onClick={acting.onExit}>
                  {bt("acting_exit", lang)}
                </button>
              )}
            </header>
          )}
          {acting && <div className="hint" style={{ padding: "0 16px" }}>{bt("acting_banner", lang, { name: acting.name })}</div>}
          {flash && (
            <div style={{ padding: "12px 16px 0" }} role="status">
              <Notice tone="info">{flash}</Notice>
            </div>
          )}
          {tab === "calendar" && (
            <CalendarTab tz={tz} lang={lang} theme={theme} refreshKey={refreshKey} onOpen={(appointment) => open({ name: "appointment", appointment })} onNew={() => open({ name: "pickClient" })} />
          )}
          {tab === "clients" && (
            <div className="content">
              <button type="button" className="button button--small button--secondary" onClick={() => open({ name: "broadcast" })}>
                {bt("broadcast", lang)}
              </button>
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
        <ServiceList services={available} lang={lang} onPick={onPick} />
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
