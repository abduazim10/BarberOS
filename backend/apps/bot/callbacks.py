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
