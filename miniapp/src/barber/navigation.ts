/**
 * Навигация кабинета — стек экранов поверх вкладок. «Назад» (кнопка Telegram) снимает верхний экран.
 * Та же функция navigate, что у клиента, только со своими экранами.
 */

import type { BarberAppointment, BarberClient, BarberService } from "./types";

export type BarberStep =
  | { name: "tabs" }
  | { name: "appointment"; appointment: BarberAppointment }
  | { name: "reschedule"; appointment: BarberAppointment }
  | { name: "pickClient" }
  | { name: "pickService"; client: BarberClient }
  | { name: "pickTime"; client: BarberClient; service: BarberService }
  | { name: "client"; clientId: string }
  | { name: "service"; service: BarberService | null }
  | { name: "schedule" }
  | { name: "timeOff" }
  | { name: "promos" }
  | { name: "broadcast" }
  | { name: "rules" }
  | { name: "reviews" }
  | { name: "profile" }
  | { name: "theme" }
  | { name: "expense" }
  | { name: "shop" }
  | { name: "shopExpense" }
  | { name: "manageBarber"; workspaceId: string; displayName: string };

export type BarberAction = { type: "open"; step: BarberStep } | { type: "back" } | { type: "home" };

export function barberNavigate(stack: BarberStep[], action: BarberAction): BarberStep[] {
  switch (action.type) {
    case "open":
      return [...stack, action.step];
    case "back":
      return stack.length > 1 ? stack.slice(0, -1) : stack;
    case "home":
      return [{ name: "tabs" }];
  }
}
