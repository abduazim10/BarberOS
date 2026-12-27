from __future__ import annotations

from uuid import uuid4

from django.db import models
from django.db.models.functions import Lower

from apps.core.models import TenantModel


class PrepaymentType(models.TextChoices):
    NONE = "none", "Без предоплаты"
    FIXED = "fixed", "Фиксированная сумма"
    PERCENT = "percent", "Процент от цены"


# Границы значений. Это технические рамки от опечаток, а не бизнес-правила:
# барбер сам решает, сколько стоит и длится услуга, в этих пределах.
MIN_DURATION_MIN = 5
MAX_DURATION_MIN = 12 * 60
DURATION_STEP_MIN = 5
MAX_BUFFER_MIN = 120
MAX_PRICE = 100_000_000


def service_photo_path(instance: Service, filename: str) -> str:
    return f"services/{instance.workspace_id}/{uuid4().hex}.jpg"


class Service(TenantModel):
    """Услуга барбера (раздел 7 спецификации).

    Удаление — мягкое (archived_at): на услугу будут ссылаться прошлые записи,
    а в записи копируются название, цена и длительность на момент записи.
    """

    name = models.CharField(max_length=128)
    description = models.CharField(max_length=1000, blank=True)
    # Раздел в списке услуг («Волосы», «Ногти») и фото работы — для интерфейсов D62.
    category = models.CharField(max_length=40, blank=True)
    photo = models.ImageField(upload_to=service_photo_path, blank=True)
    price = models.DecimalField(max_digits=14, decimal_places=2)
    duration_min = models.PositiveSmallIntegerField()
    buffer_before_min = models.PositiveSmallIntegerField(default=0)
    buffer_after_min = models.PositiveSmallIntegerField(default=0)
    # Предоплата действует только на тарифе 2; проверка тарифа появится вместе с подписками.
    prepayment_type = models.CharField(max_length=8, choices=PrepaymentType.choices, default=PrepaymentType.NONE)
    prepayment_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0, price__lte=MAX_PRICE), name="service_price_range"),
            models.CheckConstraint(
                condition=models.Q(duration_min__gte=MIN_DURATION_MIN, duration_min__lte=MAX_DURATION_MIN),
                name="service_duration_range",
            ),
            models.CheckConstraint(
                condition=models.Q(buffer_before_min__lte=MAX_BUFFER_MIN, buffer_after_min__lte=MAX_BUFFER_MIN),
                name="service_buffer_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(prepayment_type="none", prepayment_value__isnull=True)
                    | models.Q(prepayment_type="fixed", prepayment_value__gt=0)
                    | models.Q(prepayment_type="percent", prepayment_value__gte=1, prepayment_value__lte=100)
                ),
                name="service_prepayment_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"Service({self.name})"


class DiscountKind(models.TextChoices):
    PERCENT = "percent", "Процент"
    FIXED = "fixed", "Сумма"


class Promo(TenantModel):
    """Скидка или промокод барбера (D58). Без кода — действует на все записи в свои даты;
    с кодом — только если клиент ввёл код, и один раз на клиента.

    В шопе владелец заводит их в кабинете мастера (D56)."""

    title = models.CharField(max_length=128)
    code = models.CharField(max_length=32, blank=True)
    kind = models.CharField(max_length=8, choices=DiscountKind.choices)
    value = models.DecimalField(max_digits=14, decimal_places=2)
    # Пусто — на все услуги.
    service = models.ForeignKey(Service, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(value__gt=0), name="promo_value_positive"),
            models.CheckConstraint(
                condition=~models.Q(kind="percent") | models.Q(value__lte=100), name="promo_percent_max"
            ),
            models.UniqueConstraint(
                "workspace", Lower("code"), condition=~models.Q(code=""), name="promo_code_unique_ci"
            ),
        ]

    def __str__(self) -> str:
        return f"Promo({self.title})"
