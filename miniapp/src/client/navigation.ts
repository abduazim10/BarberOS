/**
 * Навигация клиента — стек экранов. «Назад» (кнопка Telegram) снимает верхний экран.
 * Логика без React, поэтому её легко проверить тестами.
 */

import type { MyAppointment, Service } from "../types";

export type Step =
  | { name: "barber" }
  | { name: "services" }
  | { name: "time"; service: Service; reschedule?: MyAppointment }
  | { name: "confirm"; service: Service; start: string; reschedule?: MyAppointment }
  | { name: "done"; appointment: MyAppointment; rescheduled: boolean }
  | { name: "pay"; appointment: MyAppointment }
  | { name: "my" };

export type Action = { type: "open"; step: Step } | { type: "back" } | { type: "reset"; step: Step };

export function navigate(stack: Step[], action: Action): Step[] {
  switch (action.type) {
    case "open":
      return [...stack, action.step];
    case "back":
      return stack.length > 1 ? stack.slice(0, -1) : stack;
    case "reset":
      return [action.step];
  }
}

/** Услуга, восстановленная из записи — для подбора нового времени при переносе. */
export function serviceOfAppointment(appointment: MyAppointment): Service {
  return {
    id: appointment.service_id,
    name: appointment.service_name,
    description: "",
    category: "",
    photo: null,
    price: appointment.price,
    sale_price: null, // цена со скидкой уже в записи
    duration_min: appointment.duration_min,
    prepayment_amount: null, // при переносе предоплата остаётся за записью
  };
}
