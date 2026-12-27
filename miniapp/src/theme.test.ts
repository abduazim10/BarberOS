import { describe, expect, it } from "vitest";

import { nextAppointment } from "./barber/CalendarTab";
import { layoutTimeline } from "./barber/timeline";
import type { BarberAppointment } from "./barber/types";
import { monthWeeks, partsOfDay } from "./format";
import { categoriesOf } from "./services";
import { asTheme, salonWords, themesFor } from "./theme";

const TZ = "Asia/Tashkent";
const at = (time: string) => `2026-12-28T${time}:00+05:00`;

describe("интерфейсы (D62)", () => {
  it("из ссылки и хранилища берём только известный вид", () => {
    expect(asTheme("nude")).toBe("nude");
    expect([asTheme("classic"), asTheme(null), asTheme("toString")]).toEqual([null, null, null]);
  });

  it("барберу — барберские виды, мастеру и салону — салонные (D71)", () => {
    expect(themesFor(false)).toEqual(["night", "day"]);
    expect(themesFor(true)).toEqual(["dawn", "nude"]);
  });

  it("в салонных видах барбершоп становится салоном, а barber — master", () => {
    expect(salonWords("Убрать из барбершопа? Барбершоп")).toBe("Убрать из салона? Салон");
    expect(salonWords("Barberni barbershopdan, SalonOS")).toBe("Masterni salondan, SalonOS");
  });

  it("время делится на утро, день и вечер по часам мастера", () => {
    const starts = [at("11:45"), at("12:00"), at("18:00")];
    expect(partsOfDay(starts, TZ)).toEqual([
      { part: "morning", starts: [starts[0]] },
      { part: "afternoon", starts: [starts[1]] },
      { part: "evening", starts: [starts[2]] },
    ]);
    expect(partsOfDay([], TZ)).toEqual([]);
  });

  it("календарь месяца начинается с понедельника", () => {
    const january = monthWeeks("2027-01-15"); // 1 января 2027 — пятница
    expect(january.slice(0, 5)).toEqual([null, null, null, null, "2027-01-01"]);
    expect(january).toHaveLength(4 + 31);
  });

  it("разделы — в порядке услуг, без пустых и повторов", () => {
    expect(categoriesOf([{ category: "Ногти" }, { category: "" }, { category: "Волосы" }, { category: "Ногти" }])).toEqual(["Ногти", "Волосы"]);
  });

  it("на шкале дня соседние записи не перекрываются, а короткая остаётся удобной для нажатия", () => {
    const layout = layoutTimeline(
      [
        { id: "a", start_at: at("10:30"), duration_min: 30 },
        { id: "b", start_at: at("11:00"), duration_min: 90 },
      ],
      TZ,
    );
    const [a, b] = [layout!.blocks.get("a")!, layout!.blocks.get("b")!];
    expect(a.height).toBeGreaterThanOrEqual(40);
    expect(a.top + a.height).toBeLessThan(b.top);
    expect(layout!.hours.map((hour) => hour.label)).toEqual(["10:00", "11:00", "12:00", "13:00"]);
    expect(layoutTimeline([], TZ)).toBeNull();
  });

  it("следующий клиент — ближайшая подтверждённая запись, которую не отменили", () => {
    const visit = (id: string, end: string, extra = {}) =>
      ({ id, start_at: at("10:00"), end_at: at(end), status: "confirmed", client_reply: "", ...extra }) as BarberAppointment;
    const list = [visit("прошла", "11:00"), visit("не придёт", "13:00", { client_reply: "cant_come" }), visit("отменена", "13:00", { status: "cancelled" }), visit("следующая", "14:00")];
    expect(nextAppointment(list, new Date(at("12:00")))?.id).toBe("следующая");
  });
});
