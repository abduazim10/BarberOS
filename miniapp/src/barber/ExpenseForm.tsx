import { useState } from "react";

import { todayIn } from "../format";
import type { Language } from "../types";
import { Footer, ScreenHeader } from "../ui";
import { barberApi } from "./api";
import { describeError } from "./errors";
import { bt } from "./texts";
import type { ExpenseCategory } from "./types";
import { Field, Notice } from "./ui";

const CATEGORIES: ExpenseCategory[] = ["rent", "supplies", "tools", "ads", "other"];

/** Новый расход: сумма, категория из списка (D27), дата, комментарий. */
export function ExpenseForm({
  tz,
  lang,
  shop = false,
  onBack,
  onSaved,
}: {
  tz: string;
  lang: Language;
  /** Расход барбершопа (аренда и т. п.) — отдельно от расходов барбера (3.16, п. 6). */
  shop?: boolean;
  onBack: () => void;
  onSaved: () => void;
}) {
  const today = todayIn(tz);
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState<ExpenseCategory>(shop ? "rent" : "supplies");
  const [occurredOn, setOccurredOn] = useState(today);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await (shop ? barberApi.addShopExpense : barberApi.addExpense)({
        amount: amount.replace(/\s/g, ""),
        category,
        occurred_on: occurredOn,
        comment: comment.trim(),
      });
      onSaved();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="screen">
      <ScreenHeader title={bt(shop ? "new_shop_expense" : "new_expense", lang)} onBack={onBack} />
      <div className="content">
        <Field label={bt("expense_amount", lang)} inputMode="numeric" value={amount} onChange={(event) => setAmount(event.target.value)} />
        <div className="field__label">{bt("expense_category", lang)}</div>
        <div className="chips" role="group">
          {CATEGORIES.map((value) => (
            <button key={value} type="button" className="chip-button" aria-pressed={category === value} onClick={() => setCategory(value)}>
              {bt(`cat_${value}`, lang)}
            </button>
          ))}
        </div>
        <Field label={bt("expense_date", lang)} type="date" max={today} value={occurredOn} onChange={(event) => setOccurredOn(event.target.value)} />
        <Field label={bt("expense_comment", lang)} value={comment} maxLength={500} onChange={(event) => setComment(event.target.value)} />
        {error !== null && <Notice>{describeError(error, lang)}</Notice>}
      </div>
      <Footer>
        <button type="button" className="button" disabled={busy || !amount.trim()} onClick={save}>
          {bt("save", lang)}
        </button>
      </Footer>
    </div>
  );
}
