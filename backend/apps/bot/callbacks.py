"""Префиксы callback_data кнопок бота. Одно место для уведомлений (кто создаёт кнопки)
и обработчиков (кто их принимает). Длина callback_data в Telegram — до 64 байт.
"""

LANGUAGE = "lang:"  # lang:ru
PICK_BARBER = "barber:"  # barber:<slug>
CANCEL_APPOINTMENT = "apt_cancel:"  # барбер нажал [Отменить] под новой записью
KEEP_APPOINTMENT = "apt_keep"  # барбер передумал отменять
ATTENDED = "att_yes:"  # «Клиент пришёл?» → Да
NO_SHOW = "att_no:"  # «Клиент пришёл?» → Нет
PAID_CASH = "pay_cash:"
PAID_CARD = "pay_card:"
PAY_CLAIM = "pay_claim:"  # клиент нажал [Я оплатил]
PAY_OK = "pay_ok:"  # барбер: [Деньги пришли]
PAY_NO = "pay_no:"  # барбер: [Не пришли]
ADMIN_CONFIRM = "adm_ok:"  # админ подтверждает остановку или удаление барбера
ADMIN_CANCEL = "adm_no:"
CLIENT_COMING = "come:"  # клиент: «Получится прийти?» → [Приду] (D37)
CLIENT_CANT_COME = "cant:"  # клиент: [Не смогу]
RATE = "rate:"  # клиент оценил визит: rate:<1–5>:<id записи> (D40)
REVIEW_SKIP = "rv_skip"  # клиент: [Без комментария] после оценки
