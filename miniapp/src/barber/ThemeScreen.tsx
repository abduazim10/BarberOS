import { useEffect, useLayoutEffect, useState } from "react";

import { Icon } from "../icons";
import { showBackButton } from "../telegram";
import { applyTheme, BARBER_THEMES, SALON_THEMES, type Theme } from "../theme";
import type { Language } from "../types";
import { Footer } from "../ui";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { Profile } from "./types";
import { Notice, Segmented } from "./ui";

interface Props {
  /** Выбранный интерфейс; "" — первый вход, ещё не выбирали (D62). */
  current: Theme | "";
  lang: Language;
  onBack?: () => void;
  onSaved: (profile: Profile) => void;
}

/** Выбор интерфейса: при первом входе и в «Ещё» → «Интерфейс». Экран сразу перекрашивается в выбранный вид. */
export function ThemeScreen({ current, lang, onBack, onSaved }: Props) {
  const [picked, setPicked] = useState<Theme>(current || "night");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const salon = SALON_THEMES.includes(picked);

  useEffect(() => (onBack ? showBackButton(onBack) : undefined), [onBack]);
  useLayoutEffect(() => applyTheme(picked, false), [picked]);
  // Ушли без сохранения — возвращаем прежний вид. Именно layout-эффект: его очистка идёт раньше,
  // чем кабинет применит только что сохранённый вид.
  useLayoutEffect(() => () => applyTheme(current || "night", false), [current]);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(await barberApi.updateProfile({ theme: picked }));
    } catch (caught) {
      setError(caught);
      setBusy(false);
    }
  }

  return (
    <div className="screen">
      <div className="content">
        <div className="page-head">
          <div>
            <h1 className="page-title">{bt(current ? "interface" : "interface_first", lang)}</h1>
            <p className="muted">{bt("interface_hint", lang)}</p>
          </div>
        </div>
        <Segmented
          value={salon ? "salon" : "barber"}
          onChange={(kind) => setPicked((kind === "salon" ? SALON_THEMES : BARBER_THEMES)[0])}
          options={[
            { value: "barber", label: bt("kind_barber", lang) },
            { value: "salon", label: bt("kind_salon", lang) },
          ]}
        />
        <div className="looks">
          {(salon ? SALON_THEMES : BARBER_THEMES).map((theme) => (
            <button key={theme} type="button" className="look" aria-pressed={theme === picked} onClick={() => setPicked(theme)}>
              <img src={`${import.meta.env.BASE_URL}themes/${theme}.webp`} alt="" width={390} height={844} />
              <span className="look__name">
                {bt(`theme_${theme}`, lang)}
                {theme === picked && (
                  <span className="look__check">
                    <Icon name="check" size={16} />
                  </span>
                )}
              </span>
            </button>
          ))}
        </div>
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={busy} onClick={save}>
          {bt(current ? "save" : "continue", lang)}
        </button>
      </Footer>
    </div>
  );
}
