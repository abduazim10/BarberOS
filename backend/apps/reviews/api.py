"""Отзывы в API: список для барбера и админа, рейтинг для клиента (раздел 3.14)."""

from __future__ import annotations

from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import QuerySet

from apps.workspaces.models import Workspace

from .models import Review
from .services import RatingSummary, rating_summary

REVIEWS_LIMIT = 200


def serialize_review(review: Review, tz: ZoneInfo, *, for_admin: bool = False) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": str(review.id),
        "rating": review.rating,
        "text": review.text,
        "service_name": review.appointment.service_name,
        "hidden": review.hidden_at is not None,
    }
    if for_admin:  # мастер не видит, кто и когда оставил отзыв (D69)
        item["created_at"] = review.created_at.astimezone(tz).isoformat()
        item["client_name"] = review.client.name
        item["visit_at"] = review.appointment.start_at.astimezone(tz).isoformat()
        item["hidden_at"] = review.hidden_at.astimezone(tz).isoformat() if review.hidden_at else None
    return item


def reviews_payload(workspace: Workspace, *, for_admin: bool = False) -> dict[str, Any]:
    """Сводка и последние отзывы. Вызывать в контексте workspace барбера."""
    tz = ZoneInfo(workspace.timezone)
    reviews: QuerySet[Review] = Review.objects.select_related("client", "appointment").order_by("-created_at")
    return {
        "summary": summary_payload(rating_summary()),
        "items": [serialize_review(review, tz, for_admin=for_admin) for review in reviews[:REVIEWS_LIMIT]],
    }


def summary_payload(summary: RatingSummary | None) -> dict[str, Any] | None:
    if summary is None:
        return None
    return {"average": str(summary.average) if summary.average is not None else None, "count": summary.count}
