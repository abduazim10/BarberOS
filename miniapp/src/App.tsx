/**
 * Точка входа Mini App: вход по initData → выбор режима по адресу.
 * Адрес задаёт бот: ?mode=client&barber=<slug> (режимы барбера и админа появятся позже).
 */

import { useEffect, useState } from "react";

import { ApiError, api } from "./api";
import { ClientApp } from "./client/ClientApp";
import { errorText, t } from "./i18n";
import { closeMiniApp, initData, prepareTelegramUi } from "./telegram";
import type { Language, User } from "./types";
import { Message, Spinner } from "./ui";

function languageFromBrowser(): Language {
  return navigator.language.toLowerCase().startsWith("uz") ? "uz" : "ru";
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [lang, setLang] = useState<Language>(languageFromBrowser());
  const params = new URLSearchParams(window.location.search);
  const barberSlug = params.get("barber");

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
  if (!user) return <Spinner />;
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
  return <ClientApp slug={barberSlug} lang={lang} onLanguage={changeLanguage} />;
}
