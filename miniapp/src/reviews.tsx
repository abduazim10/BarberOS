/**
 * Оценки и отзывы клиентов (раздел 3.14, D40): сводка и список.
 * Один компонент для кабинета барбера и админ-панели; админу видна кнопка «Скрыть/Вернуть».
 */

import type { ReactNode } from "react";

import { dayOf, dayTitle } from "./format";
import type { Language } from "./types";

export interface Review {
  id: string;
  rating: number;
  text: string;
  service_name: string;
  hidden: boolean;
  /** Кто и когда — только для админа (D69). */
  client_name?: string;
  visit_at?: string;
}

export interface RatingSummary {
  /** Средняя оценка с одним знаком ("4.8"); null — оценок нет. */
  average: string | null;
  count: number;
}

export interface ReviewsPayload {
  summary: RatingSummary | null;
  items: Review[];
}

const TEXTS = {
  title: { ru: "Отзывы", uz: "Fikrlar" },
  empty: {
    ru: "Пока нет оценок. Через час после визита бот попросит клиента оценить его.",
    uz: "Hozircha baholar yo‘q. Tashrifdan bir soat o‘tib bot mijozdan baholashni so‘raydi.",
  },
  count: { ru: "оценок: {n}", uz: "baholar: {n}" },
  public_from: {
    ru: "Клиенты увидят рейтинг, когда наберётся 5 оценок.",
    uz: "Baholar soni 5 taga yetganda mijozlar reytingni ko‘radi.",
  },
  hidden: { ru: "скрыт администратором", uz: "administrator yashirgan" },
} satisfies Record<string, Record<Language, string>>;

export function reviewText(key: keyof typeof TEXTS, lang: Language, values: Record<string, string> = {}): string {
  return (TEXTS[key][lang] ?? TEXTS[key].ru).replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? "");
}

/** «4.8» → «4,8» по-русски; узбекская запись тоже с запятой. */
export function formatRating(average: string): string {
  return average.replace(".", ",");
}

export function Stars({ value }: { value: number }) {
  const rounded = Math.round(value);
  return (
    <span className="stars" aria-label={`${value} / 5`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <span key={star} className={star <= rounded ? "stars__on" : "stars__off"} aria-hidden="true">
          ★
        </span>
      ))}
    </span>
  );
}

export function RatingSummaryCard({ summary, lang, showPublicHint }: { summary: RatingSummary; lang: Language; showPublicHint: boolean }) {
  if (!summary.average) return null;
  return (
    <div className="card rating-summary">
      <div className="rating-summary__value">{formatRating(summary.average)}</div>
      <div>
        <Stars value={Number(summary.average)} />
        <div className="hint">{reviewText("count", lang, { n: String(summary.count) })}</div>
      </div>
      {showPublicHint && summary.count < 5 && <div className="hint rating-summary__note">{reviewText("public_from", lang)}</div>}
    </div>
  );
}

export function ReviewList({
  data,
  tz,
  lang,
  action,
  showPublicHint = false,
}: {
  data: ReviewsPayload;
  tz: string;
  lang: Language;
  /** Кнопка у каждого отзыва (у админа — скрыть/вернуть). */
  action?: (review: Review) => ReactNode;
  showPublicHint?: boolean;
}) {
  if (data.items.length === 0) return <div className="hint">{reviewText("empty", lang)}</div>;
  return (
    <>
      {data.summary && <RatingSummaryCard summary={data.summary} lang={lang} showPublicHint={showPublicHint} />}
      {data.items.map((review) => (
        <div key={review.id} className={`card review${review.hidden ? " review--hidden" : ""}`}>
          <div className="review__head">
            <Stars value={review.rating} />
            {review.visit_at && <span className="hint">{dayTitle(dayOf(review.visit_at, tz), lang)}</span>}
          </div>
          {review.text && <div className="review__text">{review.text}</div>}
          <div className="hint">
            {[review.client_name, review.service_name, review.hidden && reviewText("hidden", lang)].filter(Boolean).join(" · ")}
          </div>
          {action?.(review)}
        </div>
      ))}
    </>
  );
}
