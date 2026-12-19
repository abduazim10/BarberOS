"""Оценки и отзывы (раздел 3.14, решение D40). Бизнес-правила без Telegram и HTTP.

- Оценить можно только завершённый визит, один раз, от 1 до 5.
- Текст добавляется один раз и не длиннее MAX_REVIEW_TEXT.
- Рейтинг — среднее по нескрытым отзывам; публично — от PUBLIC_RATING_MIN_COUNT оценок.

Все функции работают в контексте рабочего пространства барбера (tenant_context).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone

from apps.audit.services import record_event
from apps.booking.models import Appointment, AppointmentStatus
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.workspaces.models import Workspace

from .models import MAX_RATING, MAX_REVIEW_TEXT, MIN_RATING, Review

# Сколько оценок нужно, чтобы показывать рейтинг всем (D40, [Рек.]): одна-две оценки
# ещё ничего не говорят о мастере.
PUBLIC_RATING_MIN_COUNT = 5


@dataclass(frozen=True)
class RatingSummary:
    average: Decimal | None  # с одним знаком после запятой; None — оценок нет
    count: int


def rate_visit(appointment: Appointment, rating: int) -> Review:
    """Клиент поставил оценку визиту. Повторная оценка того же визита — ошибка already_rated."""
    if not MIN_RATING <= rating <= MAX_RATING:
        raise DomainError("bad_rating", "Оценка — от 1 до 5")
    if appointment.status != AppointmentStatus.COMPLETED:
        raise DomainError("not_rateable", "Оценить можно только состоявшийся визит")
    try:
        with transaction.atomic():  # точка сохранения: дубль не ломает внешнюю транзакцию
            return Review.objects.create(appointment=appointment, client_id=appointment.client_id, rating=rating)
    except IntegrityError as error:
        raise DomainError("already_rated", "Этот визит уже оценён") from error


def add_review_text(review: Review, text: str) -> Review:
    """Клиент дописал несколько слов к своей оценке. Дописать можно один раз."""
    text = text.strip()[:MAX_REVIEW_TEXT]
    if not text:
        raise DomainError("empty_review", "Напишите хотя бы пару слов")
    with transaction.atomic():
        review = Review.objects.select_for_update().get(pk=review.pk)
        if review.text:
            raise DomainError("review_text_exists", "Отзыв уже дополнен")
        review.text = text
        review.text_added_at = timezone.now()
        review.save(update_fields=["text", "text_added_at", "updated_at"])
    return review


def rating_summary() -> RatingSummary:
    """Рейтинг барбера из текущего контекста: среднее и количество нескрытых оценок."""
    result = Review.objects.filter(hidden_at__isnull=True).aggregate(average=Avg("rating"), count=Count("id"))
    average = result["average"]
    rounded = Decimal(str(average)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) if average is not None else None
    return RatingSummary(average=rounded, count=result["count"])


def public_rating(workspace: Workspace) -> RatingSummary | None:
    """Рейтинг для клиентов и сайта. Пока оценок меньше порога — не показываем (None)."""
    with tenant.tenant_context(workspace.id):
        summary = rating_summary()
    return summary if summary.count >= PUBLIC_RATING_MIN_COUNT else None


def set_hidden(review: Review, *, hidden: bool, admin_telegram_id: int) -> Review:
    """Админ скрывает отзыв (например, с оскорблениями) или возвращает его. Действие в журнале."""
    with transaction.atomic():
        review = Review.objects.select_for_update().get(pk=review.pk)
        if hidden == (review.hidden_at is not None):
            return review  # уже в нужном состоянии — повторное нажатие ничего не меняет
        review.hidden_at = timezone.now() if hidden else None
        review.hidden_by_admin_id = admin_telegram_id if hidden else None
        review.save(update_fields=["hidden_at", "hidden_by_admin_id", "updated_at"])
        record_event(
            action="admin.review_hidden" if hidden else "admin.review_shown",
            actor_telegram_id=admin_telegram_id,
            workspace_id=review.workspace_id,
            object_type="review",
            object_id=str(review.id),
            details={"rating": review.rating},
        )
    return review
