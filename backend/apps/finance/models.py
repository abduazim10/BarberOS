from __future__ import annotations

from django.db import models

from apps.core.models import TenantModel


class MoneyKind(models.TextChoices):
    PREPAYMENT = "prepayment", "Предоплата"
    PAYMENT = "payment", "Оплата визита"
    REFUND = "refund", "Возврат предоплаты"


class MoneyMethod(models.TextChoices):
    CARD_TRANSFER = "card_transfer", "Перевод на карту"
    CASH = "cash", "Наличные"
    CARD = "card", "Карта"


class MoneyEntry(TenantModel):
    """Одна денежная операция (раздел 5.1).

    По каждой записи операция каждого вида создаётся не больше одного раза — это проверяет
    сама база (уникальность записи и вида). Поэтому двойное нажатие «Деньги пришли»
    не создаёт двойной доход.
    """

    appointment = models.ForeignKey(
        "booking.Appointment", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    kind = models.CharField(max_length=12, choices=MoneyKind.choices)
    method = models.CharField(max_length=16, choices=MoneyMethod.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    occurred_at = models.DateTimeField()

    class Meta(TenantModel.Meta):
        ordering = ["-occurred_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["appointment", "kind"],
                condition=models.Q(appointment__isnull=False),
                name="money_entry_once_per_appointment",
            ),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="money_entry_amount_positive"),
        ]

    def __str__(self) -> str:
        return f"MoneyEntry({self.kind}, {self.amount})"
