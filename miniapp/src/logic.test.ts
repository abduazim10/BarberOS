import { describe, expect, it } from "vitest";

import { toApiError } from "./api";
import { navigate, serviceOfAppointment, type Step } from "./client/navigation";
import { addDays, dayOf, dayTitle, formatDuration, formatPrice, hoursUntil, timeOf, todayIn } from "./format";
import { errorText, t } from "./i18n";
import { isGoingBack } from "./motion";
import type { MyAppointment } from "./types";

const TASHKENT = "Asia/Tashkent";

describe("даты и время по часам барбера", () => {
  it("сегодня считается в поясе барбера, а не телефона", () => {
    // 20:30 UTC 9 декабря = 01:30 10 декабря в Ташкенте (UTC+5).
    expect(todayIn(TASHKENT, new Date("2026-12-09T20:30:00Z"))).toBe("2026-12-10");
  });

  it("время показывается по Ташкенту", () => {
    expect(timeOf("2026-12-14T06:00:00Z", TASHKENT)).toBe("11:00");
    expect(dayOf("2026-12-14T20:00:00Z", TASHKENT)).toBe("2026-12-15");
  });

  it("переход через месяц и год", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  });

  it("подписи дней на двух языках", () => {
    expect(dayTitle("2026-12-14", "ru")).toBe("Понедельник, 14 декабря");
    expect(dayTitle("2026-12-14", "uz")).toBe("Dushanba, 14 dekabr");
    expect(dayTitle("2026-12-14", "ru", "2026-12-14")).toBe("Сегодня, 14 декабря");
  });

  it("часы до записи", () => {
    expect(hoursUntil("2026-12-14T12:00:00Z", new Date("2026-12-14T00:00:00Z"))).toBe(12);
  });
});

describe("ближайший свободный день", async () => {
  const { nearestFreeDay } = await import("./client/TimeScreen");
  const day = (date: string, free: boolean) => ({ date, starts: free ? [`${date}T10:00:00+05:00`] : [] });

  it("подсказываем, только если сегодня свободного времени нет", () => {
    expect(nearestFreeDay([day("2026-12-13", false), day("2026-12-14", false), day("2026-12-15", true)], "2026-12-13")).toBe("2026-12-15");
    expect(nearestFreeDay([day("2026-12-13", true), day("2026-12-14", true)], "2026-12-13")).toBeNull();
    expect(nearestFreeDay([day("2026-12-13", false)], "2026-12-13")).toBeNull();
  });
});

describe("деньги и длительность", () => {
  it("цена с пробелами между тысячами", () => {
    expect(formatPrice("120000.00", "ru")).toBe("120 000 сум");
    expect(formatPrice("1500000", "uz")).toBe("1 500 000 so‘m");
  });

  it("длительность", () => {
    expect(formatDuration(45, "ru")).toBe("45 мин");
    expect(formatDuration(60, "ru")).toBe("1 ч");
    expect(formatDuration(90, "uz")).toBe("1 soat 30 daq");
  });
});

describe("навигация", () => {
  const barber: Step = { name: "barber" };
  const services: Step = { name: "services" };

  it("назад снимает верхний экран, но не последний", () => {
    expect(navigate([barber, services], { type: "back" })).toEqual([barber]);
    expect(navigate([barber], { type: "back" })).toEqual([barber]);
  });

  it("reset оставляет один экран", () => {
    expect(navigate([barber, services], { type: "reset", step: { name: "my" } })).toEqual([{ name: "my" }]);
  });

  it("услуга для переноса берётся из самой записи", () => {
    const appointment = { service_id: "s1", service_name: "Стрижка", price: "1", duration_min: 60 } as MyAppointment;
    expect(serviceOfAppointment(appointment)).toMatchObject({ id: "s1", duration_min: 60 });
  });

  it("анимация: назад — только когда верхний экран сняли", () => {
    expect(isGoingBack("barber/services/time", "barber/services")).toBe(true);
    expect(isGoingBack("tabs/appointment/reschedule", "tabs")).toBe(true); // «домой» в кабинете
    expect(isGoingBack("barber/services", "barber/services/time")).toBe(false); // вперёд
    expect(isGoingBack("barber/services/time/confirm", "done")).toBe(false); // «Вы записаны» — вперёд
    expect(isGoingBack("barber/services", "barber/serv")).toBe(false); // сравниваются экраны, не буквы
  });
});

describe("ошибки", () => {
  it("разбирает единый формат ошибок сервера", () => {
    const error = toApiError(409, { error: { code: "slot_unavailable", message: "Это время уже занято" } });
    expect(error.status).toBe(409);
    expect(error.code).toBe("slot_unavailable");
  });

  it("известные ошибки переводятся на узбекский", () => {
    expect(errorText("slot_unavailable", "Это время уже занято", "uz")).toBe(t("error_slot_unavailable", "uz"));
    expect(errorText("unknown", "Сообщение сервера", "ru")).toBe("Сообщение сервера");
    expect(errorText("unknown", "Сообщение сервера", "uz")).toBe(t("error_generic", "uz"));
  });
});

describe("перенос один раз", () => {
  it("ошибка лимита переносов переводится", () => {
    expect(errorText("reschedule_limit", "Запись уже переносилась", "uz")).toBe(t("already_rescheduled", "uz"));
  });
});

describe("кабинет барбера", async () => {
  const { zonedIso, weekStart, monthBounds } = await import("./format");
  const { periodOf } = await import("./barber/CalendarTab");
  const { toDayForms, toWorkDays } = await import("./barber/SettingsScreens");
  const { barberNavigate } = await import("./barber/navigation");
  const { isUnmarked } = await import("./barber/ui");

  it("время, введённое вручную, получает часовой пояс барбера", () => {
    expect(zonedIso("2026-12-14", "11:00", "Asia/Tashkent")).toBe("2026-12-14T11:00:00+05:00");
    expect(zonedIso("2026-12-14", "11:00", "UTC")).toBe("2026-12-14T11:00:00+00:00");
  });

  it("периоды календаря: неделя с понедельника, месяц целиком", () => {
    expect(weekStart("2026-12-17")).toBe("2026-12-14");
    expect(periodOf("week", "2026-12-20")).toEqual(["2026-12-14", "2026-12-20"]);
    expect(periodOf("month", "2026-02-10")).toEqual(["2026-02-01", "2026-02-28"]);
    expect(monthBounds("2028-02-03").days).toBe(29);
  });

  it("график: форма ↔ данные сервера без потерь", () => {
    const days = [
      { weekday: 0, start_time: "10:00:00", end_time: "20:00:00", break_start: "13:00:00", break_end: "14:00:00" },
      { weekday: 5, start_time: "11:00:00", end_time: "18:00:00", break_start: null, break_end: null },
    ];
    const forms = toDayForms(days);
    expect(forms[6].works).toBe(false);
    expect(toWorkDays(forms)).toEqual([
      { weekday: 0, start_time: "10:00", end_time: "20:00", break_start: "13:00", break_end: "14:00" },
      { weekday: 5, start_time: "11:00", end_time: "18:00", break_start: null, break_end: null },
    ]);
  });

  it("«назад» не снимает вкладки; «домой» возвращает к ним", () => {
    const tabs = { name: "tabs" as const };
    expect(barberNavigate([tabs], { type: "back" })).toEqual([tabs]);
    expect(barberNavigate([tabs, { name: "schedule" }], { type: "home" })).toEqual([tabs]);
  });

  it("прошедшая неотмеченная запись видна как «не отмечено»", () => {
    const base = { status: "confirmed", end_at: "2026-12-10T10:00:00Z" } as Parameters<typeof isUnmarked>[0];
    expect(isUnmarked(base, new Date("2026-12-10T11:00:00Z"))).toBe(true);
    expect(isUnmarked(base, new Date("2026-12-10T09:00:00Z"))).toBe(false);
    expect(isUnmarked({ ...base, status: "completed" }, new Date("2026-12-10T11:00:00Z"))).toBe(false);
  });
});

describe("предоплата", async () => {
  const { groupCard } = await import("./client/PayScreen");

  it("номер карты делится на группы по 4 цифры", () => {
    expect(groupCard("8600123412341234")).toBe("8600 1234 1234 1234");
  });

  it("ошибка «время на оплату истекло» переводится", () => {
    expect(errorText("hold_expired", "Время на оплату истекло", "uz")).toBe(t("error_hold_expired", "uz"));
  });
});

describe("периоды финансов", async () => {
  const { periodFor, shiftAnchor, canShift } = await import("./barber/periods");
  const today = "2026-12-10"; // четверг

  it("неделя и месяц — календарные", () => {
    expect(periodFor("week", today)).toEqual({ from: "2026-12-07", to: "2026-12-13" });
    expect(periodFor("month", today)).toEqual({ from: "2026-12-01", to: "2026-12-31" });
    expect(periodFor("yesterday", today)).toEqual({ from: "2026-12-09", to: "2026-12-09" });
    expect(periodFor("days90", today)).toEqual({ from: "2026-09-12", to: "2026-12-10" });
  });

  it("стрелки листают назад, но не дальше текущего периода", () => {
    const previousMonth = shiftAnchor("month", today, -1);
    expect(periodFor("month", today, previousMonth)).toEqual({ from: "2026-11-01", to: "2026-11-30" });
    expect(canShift("month", today, today, 1)).toBe(false);
    expect(canShift("month", previousMonth, today, 1)).toBe(true);
    expect(periodFor("week", today, shiftAnchor("week", today, -1)).from).toBe("2026-11-30");
  });
});

describe("админ-панель", async () => {
  const { daysLeft, formatDate } = await import("./admin/ui");

  it("дни до конца подписки и дата по Ташкенту", () => {
    const now = new Date("2026-12-10T10:00:00Z");
    expect(daysLeft("2026-12-13T18:59:59Z", now)).toBe(3);
    expect(daysLeft("2026-12-09T18:59:59Z", now)).toBeLessThan(0);
    expect(formatDate("2027-01-15T18:59:59Z")).toBe("15.01.2027");
    expect(formatDate(null)).toBe("—");
  });
});
