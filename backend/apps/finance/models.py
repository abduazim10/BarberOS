from __future__ import annotations

from django.db import models

from apps.core.models import BaseModel, TenantModel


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


class ExpenseCategory(models.TextChoices):
    """Готовый список категорий (D27), чтобы расходы можно было сравнивать между месяцами."""

    RENT = "rent", "Аренда"
    SUPPLIES = "supplies", "Расходники"
    TOOLS = "tools", "Инструменты"
    ADS = "ads", "Реклама"
    SALARY = "salary", "Зарплата"
    OTHER = "other", "Прочее"


class Expense(TenantModel):
    """Расход барбера, который он вносит вручную (раздел 5.1)."""

    amount = models.DecimalField(max_digits=14, decimal_places=2)
    category = models.CharField(max_length=12, choices=ExpenseCategory.choices)
    occurred_on = models.DateField()
    comment = models.CharField(max_length=500, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["-occurred_on", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0, amount__lte=1_000_000_000), name="expense_amount_range"
            ),
        ]

    def __str__(self) -> str:
        return f"Expense({self.category}, {self.amount})"


class ShopExpense(BaseModel):
    """Расход барбершопа (аренда, коммуналка), который вносит владелец шопа (раздел 3.16, п. 6).

    Не под RLS: принадлежит шопу, а не кабинету барбера. Доступ — только владельцу шопа.
    """

    shop = models.ForeignKey("workspaces.Shop", on_delete=models.CASCADE, related_name="expenses")
    # Выплата зарплаты мастеру (D57): по этой ссылке считается, сколько ему уже выплачено.
    barber = models.ForeignKey(
        "workspaces.Workspace", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    category = models.CharField(max_length=12, choices=ExpenseCategory.choices)
    occurred_on = models.DateField()
    comment = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-occurred_on", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0, amount__lte=1_000_000_000), name="shop_expense_amount_range"
            ),
        ]

    def __str__(self) -> str:
        return f"ShopExpense({self.category}, {self.amount})"
