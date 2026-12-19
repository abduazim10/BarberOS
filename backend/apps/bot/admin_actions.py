"""Подтверждение опасных действий админа кнопкой в чате бота (раздел 3.10).

Админ нажимает «Остановить» или «Удалить» в панели → бот присылает [Подтвердить] / [Отмена].
Сервис проверяет, что нажал тот же админ, подтверждение не просрочено и не использовано.
"""

from __future__ import annotations

from django.db import transaction

from apps.adminpanel.subscriptions import cancel, confirm
from apps.core.exceptions import DomainError
from apps.identity.services import BotUserProfile

from .flows import bot_user
from .replies import Reply
from .texts import t


# Как и остальные действия бота — в одной транзакции: подтверждение и сервисы блокируют строки
# (select_for_update), а это работает только внутри транзакции.
@transaction.atomic
def handle_admin_confirm(profile: BotUserProfile, confirmation_id: str) -> list[Reply]:
    user = bot_user(profile)
    try:
        text_key = confirm(user, confirmation_id)
    except DomainError:
        return [Reply(t("admin_confirm_failed", user.language))]
    return [Reply(t(text_key, user.language))]


@transaction.atomic
def handle_admin_cancel(profile: BotUserProfile, confirmation_id: str) -> list[Reply]:
    user = bot_user(profile)
    try:
        cancel(user, confirmation_id)
    except DomainError:
        return [Reply(t("admin_confirm_failed", user.language))]
    return [Reply(t("admin_action_cancelled", user.language))]
