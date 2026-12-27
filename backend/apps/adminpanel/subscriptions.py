"""Подписки барберов (разделы 3.10 и 3.11).

Жизненный цикл:
    ожидает активации ──активация──► активен ──остановка (подтверждение в боте)──► остановлен
                                       ▲                                              │
                                       └──────────────возобновление───────────────────┤
                                                                                       ▼ через 14 дней
                                       удалён ◄──удаление (подтверждение в боте)── ожидает удаления

Решения владельца:
- D29: остановка только вручную — дата «активен до» сама ничего не выключает,
  но барбер получает напоминания, а админ — сводку;
- D32: продление прибавляет срок к «активен до», а если дата прошла — к сегодняшнему дню.

Каждое действие пишется в журнал с префиксом «admin.».
"""

from __future__ import annotations

import calendar
import html
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.bot import callbacks
from apps.bot.texts import t
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.notifications.models import NotificationKind
from apps.notifications.queue import callback_button, enqueue
from apps.workspaces.models import SHOP_PLAN_CODES, Plan, PlanCode, Workspace, WorkspaceStatus

from .deletion import delete_workspace_data
from .models import AdminConfirmation, ConfirmAction

CONFIRMATION_TTL = timedelta(minutes=10)
MIN_PAYMENT_WINDOW = 5
MAX_PAYMENT_WINDOW = 1440


# --- Активация, продление, тариф ------------------------------------------------------


@transaction.atomic
def activate(admin: TelegramUser, workspace: Workspace, plan_code: str, active_until: date) -> Workspace:
    """Ожидает активации или остановлен → активен. Барберу — уведомление с клиентской ссылкой."""
    workspace = _lock(workspace)
    _ensure_not_shop_member(workspace)
    if workspace.status not in (WorkspaceStatus.PENDING_ACTIVATION, WorkspaceStatus.STOPPED):
        raise DomainError("already_active", "Мастер уже активен")
    _ensure_future(active_until)
    previous = workspace.status
    workspace.plan = _plan(plan_code, workspace)
    workspace.active_until = end_of_day(active_until, workspace)
    workspace.status = WorkspaceStatus.ACTIVE
    workspace.stopped_at = None
    workspace.save(update_fields=["plan", "active_until", "status", "stopped_at", "updated_at"])
    _sync_shop(workspace)
    _audit(admin, workspace, "admin.activated", {"from": previous, "plan": plan_code, "active_until": active_until})
    _notify_barber_activated(workspace)
    return workspace


@transaction.atomic
def extend(
    admin: TelegramUser, workspace: Workspace, *, months: int | None = None, until: date | None = None
) -> Workspace:
    """Продлить подписку на N месяцев (от «активен до» или от сегодня, D32) или до своей даты."""
    workspace = _lock(workspace)
    _ensure_not_shop_member(workspace)
    if workspace.status != WorkspaceStatus.ACTIVE:
        raise DomainError("not_active", "Продлить можно только активного мастера")
    tz = ZoneInfo(workspace.timezone)
    today = timezone.now().astimezone(tz).date()
    current = workspace.active_until.astimezone(tz).date() if workspace.active_until else None
    if until is None:
        if not months or months < 1:
            raise DomainError("bad_extension", "Укажите срок продления")
        until = add_months(max(current or today, today), months)
    elif current is not None and until <= current:
        # «Продлить» не должно сокращать подписку по ошибке (D42).
        raise DomainError("extension_shorter", f"Дата должна быть позже текущей «активен до» ({current:%d.%m.%Y})")
    _ensure_future(until)
    previous = workspace.active_until
    workspace.active_until = end_of_day(until, workspace)
    workspace.save(update_fields=["active_until", "updated_at"])
    _sync_shop(workspace)
    _audit(admin, workspace, "admin.extended", {"before": previous, "after": workspace.active_until})
    _notify_barber_activated(workspace)
    return workspace


@transaction.atomic
def change_plan(admin: TelegramUser, workspace: Workspace, plan_code: str) -> Workspace:
    """Смена тарифа. Брони, которые уже ждут оплату, доживают по старым правилам (раздел 14, п. 1)."""
    workspace = _lock(workspace)
    _ensure_not_shop_member(workspace)
    previous = workspace.plan.code if workspace.plan else None
    workspace.plan = _plan(plan_code, workspace)
    workspace.save(update_fields=["plan", "updated_at"])
    _sync_shop(workspace)
    _audit(admin, workspace, "admin.plan_changed", {"before": previous, "after": plan_code})
    return workspace


@transaction.atomic
def set_payment_window(admin: TelegramUser, workspace: Workspace, minutes: int) -> Workspace:
    """Сколько минут клиент держит время при оплате (D6). Действует для новых броней."""
    if not MIN_PAYMENT_WINDOW <= minutes <= MAX_PAYMENT_WINDOW:
        raise DomainError("bad_payment_window", "От 5 минут до 24 часов")
    workspace = _lock(workspace)
    previous = workspace.payment_window_min
    workspace.payment_window_min = minutes
    workspace.save(update_fields=["payment_window_min", "updated_at"])
    _audit(admin, workspace, "admin.payment_window_changed", {"before": previous, "after": minutes})
    return workspace


@transaction.atomic
def resume(admin: TelegramUser, workspace: Workspace, active_until: date) -> Workspace:
    """Остановлен или ожидает удаления → снова активен (например, барбер оплатил)."""
    workspace = _lock(workspace)
    _ensure_not_shop_member(workspace)
    if workspace.status not in (WorkspaceStatus.STOPPED, WorkspaceStatus.PENDING_DELETION):
        raise DomainError("not_stopped", "Возобновить можно только остановленного мастера")
    _ensure_future(active_until)
    previous = workspace.status
    workspace.status = WorkspaceStatus.ACTIVE
    workspace.stopped_at = None
    workspace.active_until = end_of_day(active_until, workspace)
    workspace.save(update_fields=["status", "stopped_at", "active_until", "updated_at"])
    _sync_shop(workspace)
    _audit(admin, workspace, "admin.resumed", {"from": previous, "active_until": active_until})
    _notify_barber_activated(workspace)
    return workspace


# --- Остановка и удаление: только после подтверждения в боте ------------------------


@transaction.atomic
def request_confirmation(admin: TelegramUser, workspace: Workspace, action: ConfirmAction) -> AdminConfirmation:
    """Первый шаг опасного действия: бот присылает админу кнопки [Подтвердить] / [Отмена]."""
    workspace = _lock(workspace)
    if action == ConfirmAction.STOP:
        _ensure_not_shop_member(workspace)
    if action == ConfirmAction.STOP and workspace.status != WorkspaceStatus.ACTIVE:
        raise DomainError("not_active", "Остановить можно только активного мастера")
    if action == ConfirmAction.DELETE and workspace.status != WorkspaceStatus.PENDING_DELETION:
        raise DomainError("not_in_deletion_queue", "Удалить можно только мастера из очереди на удаление")
    confirmation = AdminConfirmation.objects.create(
        admin_telegram_id=admin.telegram_id,
        action=action,
        workspace_id=workspace.id,
        workspace_slug=workspace.slug,
        expires_at=timezone.now() + CONFIRMATION_TTL,
    )
    lang = admin.language
    text_key = "admin_confirm_stop" if action == ConfirmAction.STOP else "admin_confirm_delete"
    enqueue(
        admin,
        NotificationKind.ADMIN_CONFIRM,
        t(text_key, lang, name=html.escape(workspace.display_name), slug=workspace.slug),
        buttons=[
            [
                callback_button(t("btn_confirm", lang), callbacks.ADMIN_CONFIRM + str(confirmation.id)),
                callback_button(t("btn_cancel", lang), callbacks.ADMIN_CANCEL + str(confirmation.id)),
            ]
        ],
    )
    _audit(admin, workspace, f"admin.{action}_requested", {})
    return confirmation


@transaction.atomic
def confirm(admin: TelegramUser, confirmation_id: str) -> str:
    """Второй шаг: админ нажал [Подтвердить] в боте. Возвращает ключ текста ответа."""
    confirmation = _pending_confirmation(admin, confirmation_id)
    confirmation.confirmed_at = timezone.now()
    confirmation.save(update_fields=["confirmed_at", "updated_at"])
    workspace = Workspace.objects.select_for_update().filter(pk=confirmation.workspace_id).first()
    if workspace is None:
        raise DomainError("barber_not_found", "Мастер не найден")

    if confirmation.action == ConfirmAction.STOP:
        if workspace.status != WorkspaceStatus.ACTIVE:
            raise DomainError("not_active", "Мастер уже не активен")
        workspace.status = WorkspaceStatus.STOPPED
        workspace.stopped_at = timezone.now()
        workspace.save(update_fields=["status", "stopped_at", "updated_at"])
        _sync_shop(workspace)
        _audit(admin, workspace, "admin.stopped", {})
        _notify_barber_stopped(workspace)
        return "admin_stopped_done"

    if workspace.status != WorkspaceStatus.PENDING_DELETION:
        raise DomainError("not_in_deletion_queue", "Мастер уже не в очереди на удаление")
    counts = delete_workspace_data(workspace)
    record_event(
        action="admin.deleted",
        actor_telegram_id=admin.telegram_id,
        workspace_id=confirmation.workspace_id,
        object_type="workspace",
        object_id=str(confirmation.workspace_id),
        details={"slug": confirmation.workspace_slug, "deleted": counts},
    )
    return "admin_deleted_done"


@transaction.atomic
def cancel(admin: TelegramUser, confirmation_id: str) -> None:
    confirmation = _pending_confirmation(admin, confirmation_id)
    confirmation.cancelled_at = timezone.now()
    confirmation.save(update_fields=["cancelled_at", "updated_at"])


def _pending_confirmation(admin: TelegramUser, confirmation_id: str) -> AdminConfirmation:
    """Подтверждение этого админа, ещё не использованное и не просроченное."""
    if admin.telegram_id not in settings.ADMIN_TELEGRAM_IDS:
        raise DomainError("not_admin", "Нет прав администратора", 403)
    parsed_id = _uuid_or_none(confirmation_id)
    confirmation = (
        AdminConfirmation.objects.select_for_update().filter(pk=parsed_id, admin_telegram_id=admin.telegram_id).first()
        if parsed_id
        else None
    )
    if confirmation is None:
        raise DomainError("confirmation_not_found", "Подтверждение не найдено")
    if confirmation.confirmed_at or confirmation.cancelled_at:
        raise DomainError("confirmation_used", "Это подтверждение уже использовано")
    if confirmation.expires_at <= timezone.now():
        raise DomainError("confirmation_expired", "Время на подтверждение истекло. Повторите действие в панели.")
    return confirmation


# --- Вспомогательное -----------------------------------------------------------------


def end_of_day(day: date, workspace: Workspace) -> datetime:
    """«Активен до 15 января» — включительно, до конца дня по часам барбера."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=ZoneInfo(workspace.timezone)) - timedelta(
        seconds=1
    )


def add_months(day: date, months: int) -> date:
    """15 января + 1 месяц = 15 февраля; 31 января + 1 месяц = 28 (29) февраля."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _ensure_future(day: date) -> None:
    if day < timezone.now().date():
        raise DomainError("date_in_past", "Дата «активен до» уже прошла")


def _plan(code: str, workspace: Workspace) -> Plan:
    if code not in PlanCode.values:
        raise DomainError("bad_plan", "Неизвестный тариф")
    # Команде — тарифы барбершопа и салона, одиночному мастеру — остальные (D46, D71).
    if (code in SHOP_PLAN_CODES) != (workspace.shop_id is not None):
        raise DomainError("bad_plan", "Этот тариф не подходит: у команды и отдельного мастера разные тарифы")
    return Plan.objects.get(code=code)


def _ensure_not_shop_member(workspace: Workspace) -> None:
    """Подписка барбера шопа меняется только через кабинет владельца (D46)."""
    if workspace.shop_id is not None and not workspace.is_shop_owner:
        raise DomainError("managed_by_shop", "Подписка этого мастера меняется через владельца салона")


def _sync_shop(workspace: Workspace) -> None:
    """Подписка шопа живёт в кабинете владельца: копируем её всем барберам шопа (D46)."""
    if not workspace.is_shop_owner:
        return
    Workspace.objects.filter(shop=workspace.shop, owner__isnull=False).exclude(pk=workspace.pk).update(
        plan=workspace.plan,
        status=workspace.status,
        active_until=workspace.active_until,
        stopped_at=workspace.stopped_at,
        updated_at=timezone.now(),
    )


def _lock(workspace: Workspace) -> Workspace:
    return Workspace.objects.select_for_update(of=("self",)).select_related("owner", "shop").get(pk=workspace.pk)


def _uuid_or_none(value: str) -> str | None:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return None


def _audit(admin: TelegramUser, workspace: Workspace, action: str, details: dict[str, object]) -> None:
    record_event(
        action=action,
        actor_telegram_id=admin.telegram_id,
        workspace_id=workspace.id,
        object_type="workspace",
        object_id=str(workspace.id),
        details={"slug": workspace.slug, **details},
    )


def _notify_barber_activated(workspace: Workspace) -> None:
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    tz = ZoneInfo(workspace.timezone)
    until = workspace.active_until.astimezone(tz).strftime("%d.%m.%Y") if workspace.active_until else ""
    link = (
        f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start=b_{workspace.slug}"
        if settings.TELEGRAM_BOT_USERNAME
        else ""
    )
    enqueue(
        barber,
        NotificationKind.SUBSCRIPTION_ACTIVATED,
        t("sub_activated", barber.language, until=until, link=html.escape(link)),
        workspace_id=workspace.id,
    )


def _notify_barber_stopped(workspace: Workspace) -> None:
    # Без workspace_id: сообщения остановленных барберов воркер не отправляет, а это — нужно.
    barber = workspace.owner
    if barber is None:
        return  # барбер ушёл из шопа (D49): сообщать некому
    enqueue(barber, NotificationKind.SUBSCRIPTION_STOPPED, t("sub_stopped", barber.language))
