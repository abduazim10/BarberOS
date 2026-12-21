from __future__ import annotations

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Func

from apps.core.models import TenantModel


class AppointmentStatus(models.TextChoices):
    """Статусы записи (раздел 4.2 спецификации)."""

    AWAITING_PAYMENT = "awaiting_payment", "Ожидает оплаты"  # этап 7
    PAYMENT_REVIEW = "payment_review", "Проверка оплаты"  # этап 7
    CONFIRMED = "confirmed", "Подтверждена"
    COMPLETED = "completed", "Завершена"  # этап 6
    NO_SHOW = "no_show", "Неявка"  # этап 6
    CANCELLED = "cancelled", "Отменена"
    EXPIRED = "expired", "Истекла"  # этап 7


# Записи в этих статусах занимают время барбера; остальные время освобождают.
SLOT_HOLDING_STATUSES = [
    AppointmentStatus.AWAITING_PAYMENT,
    AppointmentStatus.PAYMENT_REVIEW,
    AppointmentStatus.CONFIRMED,
    AppointmentStatus.COMPLETED,
]
# Эти записи ещё можно перенести или отменить.
CHANGEABLE_STATUSES = [
    AppointmentStatus.AWAITING_PAYMENT,
    AppointmentStatus.PAYMENT_REVIEW,
    AppointmentStatus.CONFIRMED,
]


class Party(models.TextChoices):
    """Кто совершил действие."""

    CLIENT = "client", "Клиент"
    BARBER = "barber", "Барбер"
    SYSTEM = "system", "Система"


class PaymentMethod(models.TextChoices):
    """Как клиент оплатил визит (раздел 3.8). Сумму вручную не вводят: цена − предоплата."""

    CASH = "cash", "Наличные"
    CARD = "card", "Карта"


class ClientReply(models.TextChoices):
    """Ответ клиента на «Получится прийти?» в напоминании за 24 часа (D37). Пусто — не ответил."""

    COMING = "coming", "Придёт"
    CANT_COME = "cant_come", "Не сможет"


class TsTzRange(Func):
    """PostgreSQL tstzrange(начало, конец, '[)') — интервал времени для проверки пересечений."""

    function = "tstzrange"
    output_field = DateTimeRangeField()


class Appointment(TenantModel):
    """Запись клиента к барберу. Одна запись — одна услуга (решение D11).

    start_at/end_at — то, что видит клиент. blocked_from/blocked_to — то же время вместе
    с буферами услуги: именно этот интервал занимает время барбера.
    Название, цена и длительность услуги копируются в запись: изменения услуги
    не меняют уже созданные записи.
    """

    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="+")
    service = models.ForeignKey("catalog.Service", on_delete=models.PROTECT, related_name="+")
    service_name = models.CharField(max_length=128)
    price = models.DecimalField(max_digits=14, decimal_places=2)  # уже со скидкой
    # Скидка или промокод при записи (D58): price = цена услуги − discount.
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    promo = models.ForeignKey("catalog.Promo", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    duration_min = models.PositiveSmallIntegerField()
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    blocked_from = models.DateTimeField()
    blocked_to = models.DateTimeField()
    status = models.CharField(max_length=24, choices=AppointmentStatus.choices, default=AppointmentStatus.CONFIRMED)
    created_by = models.CharField(max_length=8, choices=Party.choices)
    cancelled_by = models.CharField(max_length=8, choices=Party.choices, blank=True)
    cancel_reason = models.CharField(max_length=500, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    # Увеличивается при каждом изменении — помогает Mini App заметить, что запись изменилась.
    version = models.PositiveIntegerField(default=1)
    # Сколько раз запись переносил сам клиент (лимит — CLIENT_RESCHEDULE_LIMIT, решение D19).
    client_reschedule_count = models.PositiveSmallIntegerField(default=0)
    # Отметка прихода (раздел 3.8): когда барбер ответил и как клиент оплатил.
    attendance_marked_at = models.DateTimeField(null=True, blank=True)
    payment_method = models.CharField(max_length=8, choices=PaymentMethod.choices, blank=True)
    # Предоплата (раздел 3.5, только тариф 2): сумма фиксируется при записи.
    prepayment_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    hold_expires_at = models.DateTimeField(null=True, blank=True)  # до этого момента клиент оплачивает
    payment_claimed_at = models.DateTimeField(null=True, blank=True)  # когда пришёл чек
    # Чек хранится только как ссылка Telegram «photo:<file_id>» или «document:<file_id>» —
    # сами скриншоты у нас не сохраняются (раздел 8, пункт 9).
    receipt_file_ref = models.CharField(max_length=300, blank=True)
    # Ответ на «Получится прийти?» (D37). Запись он не меняет — это подсказка барберу.
    client_reply = models.CharField(max_length=12, choices=ClientReply.choices, blank=True)
    client_replied_at = models.DateTimeField(null=True, blank=True)
    # Сообщение с карточкой «Вы записаны», закреплённое в чате клиента (D39): по нему бот
    # открепляет карточку после переноса, отмены или визита.
    client_card_message_id = models.BigIntegerField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["start_at"]
        indexes = [
            models.Index(fields=["workspace", "start_at"], name="appointment_ws_start_idx"),
            models.Index(fields=["workspace", "client", "-start_at"], name="appointment_ws_client_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(end_at__gt=models.F("start_at")), name="appointment_order"),
            models.CheckConstraint(
                condition=models.Q(blocked_from__lte=models.F("start_at"), blocked_to__gte=models.F("end_at")),
                name="appointment_blocked_covers_visit",
            ),
            # Главная гарантия от двойной записи: у одного барбера не может быть двух
            # пересекающихся записей, которые занимают время. Проверяет сама база,
            # даже если в коде будет ошибка или придут параллельные запросы.
            ExclusionConstraint(
                name="appointment_no_overlap",
                expressions=[
                    ("workspace", RangeOperators.EQUAL),
                    (TsTzRange("blocked_from", "blocked_to", models.Value("[)")), RangeOperators.OVERLAPS),
                ],
                condition=models.Q(status__in=SLOT_HOLDING_STATUSES),
            ),
        ]

    def __str__(self) -> str:
        return f"Appointment({self.start_at:%Y-%m-%d %H:%M}, {self.status})"


class AppointmentEventType(models.TextChoices):
    CREATED = "created", "Создана"
    RESCHEDULED = "rescheduled", "Перенесена"
    CANCELLED = "cancelled", "Отменена"
    ATTENDANCE_MARKED = "attendance", "Отмечен приход"
    RECEIPT_SENT = "receipt", "Клиент прислал чек"
    PAYMENT_CONFIRMED = "paid", "Барбер подтвердил оплату"
    EXPIRED = "expired", "Бронь истекла"
    REFUNDED = "refunded", "Барбер вернул предоплату"
    CLIENT_REPLIED = "client_reply", "Клиент ответил «Получится прийти?»"


class AppointmentEvent(TenantModel):
    """История записи: кто, когда и что изменил."""

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="events")
    event = models.CharField(max_length=16, choices=AppointmentEventType.choices)
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24, blank=True)
    old_start_at = models.DateTimeField(null=True, blank=True)
    new_start_at = models.DateTimeField(null=True, blank=True)
    actor = models.CharField(max_length=8, choices=Party.choices)
    actor_telegram_id = models.BigIntegerField(null=True, blank=True)
    reason = models.CharField(max_length=500, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"AppointmentEvent({self.event})"
