import { useState } from "react";

import type { Language } from "../types";
import { Footer, ScreenHeader } from "../ui";
import { useLoad } from "../useLoad";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { Profile } from "./types";
import { Field, Notice, TextArea } from "./ui";

const MAX_PHOTOS = 6;

interface Props {
  profile: Profile;
  lang: Language;
  onBack: () => void;
  onSaved: (profile: Profile) => void;
}

/** Профиль и место работы: имя, описание, адрес, точка на карте, адрес ссылки, фото. */
export function ProfileScreen({ profile, lang, onBack, onSaved }: Props) {
  const [form, setForm] = useState({
    display_name: profile.display_name,
    description: profile.description,
    place_description: profile.place_description,
    arrival_note: profile.arrival_note,
    address: profile.address,
    latitude: profile.latitude ?? "",
    longitude: profile.longitude ?? "",
    slug: profile.slug,
    card_number: profile.card_number,
    card_holder: profile.card_holder,
  });
  const hasPrepaymentPlan = Boolean(profile.plan?.has_prepayment);
  const [refreshPhotos, setRefreshPhotos] = useState(0);
  const photos = useLoad(() => barberApi.photos(), [refreshPhotos]);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const set = (field: keyof typeof form) => (value: string) => {
    setSaved(false);
    setForm((current) => ({ ...current, [field]: value }));
  };

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const save = () =>
    run(async () => {
      const updated = await barberApi.updateProfile({
        ...form,
        latitude: form.latitude.trim() || null,
        longitude: form.longitude.trim() || null,
        slug: form.slug.trim().toLowerCase(),
        card_number: form.card_number.replace(/\s/g, ""),
        card_holder: form.card_holder.trim(),
      });
      onSaved(updated);
      setSaved(true);
    });

  return (
    <div className="screen">
      <ScreenHeader title={bt("profile", lang)} onBack={onBack} />
      <div className="content">
        <Field label={bt("display_name", lang)} value={form.display_name} maxLength={128} onChange={(event) => set("display_name")(event.target.value)} />
        <TextArea label={bt("about", lang)} value={form.description} maxLength={1000} onChange={set("description")} />
        <Field label={bt("address", lang)} value={form.address} maxLength={255} onChange={(event) => set("address")(event.target.value)} />
        <TextArea label={bt("place", lang)} value={form.place_description} maxLength={1000} onChange={set("place_description")} />
        <TextArea label={bt("arrival_note", lang)} value={form.arrival_note} maxLength={500} onChange={set("arrival_note")} />
        <div className="hint">{bt("arrival_note_hint", lang)}</div>
        <div className="field__label">{bt("map_point", lang)}</div>
        <div className="row-2">
          <Field label={bt("latitude", lang)} inputMode="decimal" value={form.latitude} placeholder="41.285" onChange={(event) => set("latitude")(event.target.value)} />
          <Field label={bt("longitude", lang)} inputMode="decimal" value={form.longitude} placeholder="69.203" onChange={(event) => set("longitude")(event.target.value)} />
        </div>
        <div className="hint">{bt("map_hint", lang)}</div>
        <Field label={bt("slug", lang)} value={form.slug} maxLength={32} autoCapitalize="none" onChange={(event) => set("slug")(event.target.value)} />

        <h2 className="section-title">{bt("prepayment_section", lang)}</h2>
        {hasPrepaymentPlan ? (
          <>
            <Field
              label={bt("card_number", lang)}
              inputMode="numeric"
              autoComplete="off"
              value={form.card_number}
              placeholder="8600 0000 0000 0000"
              onChange={(event) => set("card_number")(event.target.value)}
            />
            <Field label={bt("card_holder", lang)} value={form.card_holder} maxLength={64} onChange={(event) => set("card_holder")(event.target.value)} />
            <div className="hint">
              {bt("card_hint", lang)} {bt("payment_window", lang, { m: String(profile.payment_window_min) })}
            </div>
          </>
        ) : (
          <div className="hint">{bt("tariff_1_hint", lang)}</div>
        )}

        <h2 className="section-title">{bt("photos", lang)}</h2>
        <div className="thumbs">
          {photos.data?.map((photo) => (
            <div key={photo.id} className="thumb">
              <img src={photo.url} alt="" />
              <button type="button" aria-label={bt("delete", lang)} disabled={busy} onClick={() => run(async () => {
                await barberApi.deletePhoto(photo.id);
                setRefreshPhotos((value) => value + 1);
              })}>
                ×
              </button>
            </div>
          ))}
        </div>
        {(photos.data?.length ?? 0) < MAX_PHOTOS && (
          <label className="button button--small button--secondary" style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            {bt("add_photo", lang)}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void run(async () => {
                  await barberApi.addPhoto(file);
                  setRefreshPhotos((value) => value + 1);
                });
              }}
            />
          </label>
        )}

        {saved && <Notice tone="info">{bt("saved", lang)}</Notice>}
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={busy || !form.display_name.trim()} onClick={save}>
          {bt("save", lang)}
        </button>
      </Footer>
    </div>
  );
}
