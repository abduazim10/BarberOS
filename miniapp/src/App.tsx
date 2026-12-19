/**
 * Точка входа Mini App: вход по initData → выбор режима по адресу.
 * Адрес задаёт бот: ?mode=client&barber=<slug> — клиент, ?mode=client&shop=<slug> — клиент барбершопа,
 * ?mode=barber — кабинет барбера
 * и ?mode=admin — админ-панель владельца платформы.
 */

import { useEffect, useState } from "react";

import { ApiError, api } from "./api";
import { AdminApp } from "./admin/AdminApp";
import { BarberApp } from "./barber/BarberApp";
import { ClientApp } from "./client/ClientApp";
import { ShopScreen } from "./client/ShopScreen";
import { errorText, t } from "./i18n";
import { closeMiniApp, enableTapHaptics, initData, prepareTelegramUi } from "./telegram";
import type { Language, Roles, User } from "./types";
import { Message, Skeleton } from "./ui";

function languageFromBrowser(): Language {
  return navigator.language.toLowerCase().startsWith("uz") ? "uz" : "ru";
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [roles, setRoles] = useState<Roles | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [lang, setLang] = useState<Language>(languageFromBrowser());
  const params = new URLSearchParams(window.location.search);
  const barberSlug = params.get("barber");
  const shopSlug = params.get("shop");
  const mode = params.get("mode");

  useEffect(() => enableTapHaptics(), []);

  useEffect(() => {
    prepareTelegramUi();
    const data = initData();
    if (!data) {
      setError(new ApiError(401, "no_init_data", ""));
      return;
    }
    api
      .login(data)
      .then((session) => {
        setUser(session.user);
        setRoles(session.roles);
        setLang(session.user.language);
      })
      .catch((caught: unknown) => setError(caught instanceof ApiError ? caught : new ApiError(0, "error", "")));
  }, []);

  function changeLanguage(next: Language) {
    setLang(next);
    api.setLanguage(next).catch(() => undefined); // язык на экране меняется сразу, сохранение — в фоне
  }

  if (error?.code === "no_init_data") return <Message text={t("open_from_telegram", lang)} />;
  if (error) return <Message text={errorText(error.code, error.message, lang)} />;
  if (!user) return <Skeleton />;
  // Кабинет барбера: адрес задаёт кнопка «Мой кабинет» в боте, а роль проверяет сервер.
  if (mode === "barber" && roles?.barber) return <BarberApp lang={lang} onLanguage={changeLanguage} />;
  // Админ-панель: кнопка «Админ-панель» в боте; доступ ещё раз проверяет сервер.
  if (mode === "admin" && roles?.is_admin) return <AdminApp lang={lang} onLanguage={changeLanguage} />;
  if (!user.has_verified_phone) {
    return (
      <Message
        title={t("phone_required_title", lang)}
        text={t("phone_required_text", lang)}
        action={
          <button type="button" className="button" onClick={closeMiniApp}>
            {t("close", lang)}
          </button>
        }
      />
    );
  }
  if (shopSlug && !barberSlug) return <ShopClient shop={shopSlug} lang={lang} onLanguage={changeLanguage} />;
  return <ClientApp slug={barberSlug} lang={lang} onLanguage={changeLanguage} />;
}

/** Клиент барбершопа: сначала список мастеров, после выбора — обычная запись к мастеру. */
function ShopClient({ shop, lang, onLanguage }: { shop: string; lang: Language; onLanguage: (lang: Language) => void }) {
  const [picked, setPicked] = useState<string | null>(null);
  if (picked) return <ClientApp key={picked} slug={picked} lang={lang} onLanguage={onLanguage} onExit={() => setPicked(null)} />;
  return <ShopScreen slug={shop} lang={lang} onLanguage={onLanguage} onPick={setPicked} />;
}
