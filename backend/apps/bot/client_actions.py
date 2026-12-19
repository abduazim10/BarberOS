"""Кнопки клиента в чате с ботом (разделы 3.7 и 3.14 спецификации):

- напоминание за 24 ч: [Приду] / [Не смогу] (D37);
- после визита: оценка 1–5 ★, затем по желанию несколько слов или [Без комментария] (D40).

Каждое нажатие проверяется заново: клиент находит только свои записи (client_appointment),
поэтому подделанная кнопка с чужим ID ничего не даст. Повторное нажатие ничего не меняет.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import transaction

from apps.booking.services import client_can_reschedule, record_client_reply
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.identity.services import BotUserProfile
from apps.reviews.models import Review
from apps.reviews.services import add_review_text, rate_visit

from . import barber_actions, callbacks
from .flows import bot_user, mini_app_url
from .payment_actions import client_appointment
from .replies import Reply, callback, web_app
from .texts import t

REVIEW_ACTION_PREFIX = "review:"

_REPLY_ERRORS = {"already_replied": "already_replied", "not_active": "appointment_not_active"}
_RATING_ERRORS = {"already_rated": "already_rated", "not_rateable": "not_rateable", "bad_rating": "not_rateable"}


# --- «Получится прийти?» (D37) -----------------------------------------------------------


@transaction.atomic
def handle_client_reply(profile: BotUserProfile, appointment_id: str, coming: bool) -> list[Reply]:
    user = bot_user(profile)
    lang = user.language
    appointment = client_appointment(user, appointment_id)
    if appointment is None:
        return [Reply(t("appointment_not_found", lang))]
    try:
        with tenant.tenant_context(appointment.workspace_id):
            appointment = record_client_reply(appointment, coming=coming, actor_telegram_id=user.telegram_id)
    except DomainError as error:
        return [Reply(t(_REPLY_ERRORS.get(error.error_code, "appointment_not_active"), lang))]
    if coming:
        return [Reply(t("reply_coming", lang))]
    if client_can_reschedule(appointment) and settings.MINI_APP_URL:
        button = web_app(t("btn_reschedule", lang), mini_app_url(mode="client"))
        return [Reply(t("reply_cant_come_reschedule", lang), buttons=[[button]])]
    return [Reply(t("reply_cant_come_contact", lang))]


# --- Оценка и отзыв (D40) ------------------------------------------------------------------


@transaction.atomic
def handle_rating(profile: BotUserProfile, data: str) -> list[Reply]:
    """data — «<оценка>:<id записи>» из кнопки «N ★»."""
    user = bot_user(profile)
    lang = user.language
    rating_text, _, appointment_id = data.partition(":")
    appointment = client_appointment(user, appointment_id)
    if appointment is None or not rating_text.isdigit():
        return [Reply(t("appointment_not_found", lang))]
    try:
        with tenant.tenant_context(appointment.workspace_id):
            review = rate_visit(appointment, int(rating_text))
    except DomainError as error:
        return [Reply(t(_RATING_ERRORS.get(error.error_code, "not_rateable"), lang))]
    # Следующее текстовое сообщение клиента — текст отзыва (или кнопка «Без комментария»).
    _set_pending(user, REVIEW_ACTION_PREFIX + str(review.id))
    skip = [[callback(t("btn_no_comment", lang), callbacks.REVIEW_SKIP)]]
    return [Reply(t("rating_thanks", lang, stars="★" * review.rating), buttons=skip)]


@transaction.atomic
def handle_review_skip(profile: BotUserProfile) -> list[Reply]:
    user = bot_user(profile)
    if user.pending_action.startswith(REVIEW_ACTION_PREFIX):
        _set_pending(user, "")
    return [Reply(t("review_skipped", user.language))]


@transaction.atomic
def handle_text(profile: BotUserProfile, text: str) -> list[Reply]:
    """Любой текст в чате. Если клиент только что поставил оценку — это текст отзыва;
    иначе разбирает barber_actions (причина отмены записи барбером или подсказка)."""
    user = bot_user(profile)
    if not user.pending_action.startswith(REVIEW_ACTION_PREFIX):
        return barber_actions.handle_text(profile, text)
    lang = user.language
    review = _pending_review(user)
    _set_pending(user, "")
    if review is None:
        return [Reply(t("use_buttons", lang))]
    try:
        with tenant.tenant_context(review.workspace_id):
            add_review_text(review, text)
    except DomainError as error:
        if error.error_code == "empty_review":
            _set_pending(user, REVIEW_ACTION_PREFIX + str(review.id))  # пусть попробует ещё раз
            return [Reply(t("review_too_short", lang))]
        return [Reply(t("already_rated", lang))]
    return [Reply(t("review_saved", lang))]


def _pending_review(user: TelegramUser) -> Review | None:
    """Отзыв, к которому клиент пишет текст. Проверяем, что это его собственный отзыв."""
    try:
        review_id = uuid.UUID(user.pending_action.removeprefix(REVIEW_ACTION_PREFIX))
    except ValueError:
        return None
    with tenant.own_records_context(user.id):
        workspace_id = Review.all_tenants.filter(pk=review_id).values_list("workspace_id", flat=True).first()
    if workspace_id is None:
        return None
    with tenant.tenant_context(workspace_id):
        review = Review.objects.select_related("client").filter(pk=review_id).first()
    if review is None or review.client.telegram_user_id != user.id:
        return None
    return review


def _set_pending(user: TelegramUser, action: str) -> None:
    if user.pending_action != action:
        user.pending_action = action
        user.save(update_fields=["pending_action", "updated_at"])
