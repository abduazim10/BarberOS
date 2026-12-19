from __future__ import annotations

from django.db import models

from apps.core.models import TenantModel

MIN_RATING = 1
MAX_RATING = 5
MAX_REVIEW_TEXT = 1000


class Review(TenantModel):
    """Оценка визита клиентом: 1–5 звёзд и, по желанию, несколько слов.

    Одна на запись (визит), изменить нельзя. Барбер видит, но не удаляет; админ может
    скрыть отзыв — тогда он не считается в рейтинге и не показывается публично.
    """

    appointment = models.OneToOneField("booking.Appointment", on_delete=models.CASCADE, related_name="review")
    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="+")
    rating = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=MAX_REVIEW_TEXT, blank=True)
    text_added_at = models.DateTimeField(null=True, blank=True)
    hidden_at = models.DateTimeField(null=True, blank=True)
    hidden_by_admin_id = models.BigIntegerField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=MIN_RATING, rating__lte=MAX_RATING), name="review_rating_range"
            ),
        ]

    def __str__(self) -> str:
        return f"Review({self.rating})"
