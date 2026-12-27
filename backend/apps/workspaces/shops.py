"""Барбершоп (раздел 3.16): состав, приглашения в шоп, уход барбера, ссылки шопа."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.request import Request

from apps.audit.services import record_event
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser

from .invites import CreatedInvite, InviteError, create_invite, shop_barbers
from .models import Plan, PlanCode, Shop, Workspace, WorkspaceStatus

SHOP_PAYLOAD_PREFIX = "s_"
FREE_SLOT_DAYS = 7  # окно, по которому сортируем барберов шопа (D48)


def owned_shop(request: Request) -> Shop:
    """Шоп, которым владеет вошедший барбер. Остальным раздела нет — 404."""
    workspace: Workspace = request.workspace  # type: ignore[attr-defined]  # кладёт IsBarber
    if workspace.shop is None or not workspace.is_shop_owner:
        raise DomainError("not_shop_owner", "Доступно только владельцу барбершопа", http_status=404)
    return workspace.shop


def shop_link(shop: Shop) -> str | None:
    """Ссылка шопа для Instagram: t.me/<бот>?start=s_<адрес> (D47)."""
    if not settings.TELEGRAM_BOT_USERNAME:
        return None
    return f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start={SHOP_PAYLOAD_PREFIX}{shop.slug}"


def owner_workspace(shop: Shop) -> Workspace | None:
    """Кабинет владельца: в нём живёт подписка шопа (D46)."""
    return shop.workspaces.filter(owner_id=shop.owner_id).first()


def shop_status(shop: Shop) -> str:
    workspace = owner_workspace(shop)
    return workspace.status if workspace else WorkspaceStatus.STOPPED


def members(shop: Shop) -> list[Workspace]:
    """Барберы шопа: владелец первым, ушедшие не показываются (D49)."""
    rows = list(shop.workspaces.filter(owner__isnull=False).order_by("created_at"))
    return sorted(rows, key=lambda workspace: workspace.owner_id != shop.owner_id)


def invite_barber(actor: TelegramUser, shop: Shop) -> CreatedInvite:
    """Одноразовая ссылка в шоп. Сверх лимита — ошибка shop_full."""
    try:
        return create_invite(actor.telegram_id, shop=shop)
    except InviteError as error:
        raise DomainError("shop_full", f"В шопе уже {shop.max_barbers} из {shop.max_barbers} барберов") from error


@transaction.atomic
def remove_barber(actor: TelegramUser, shop: Shop, workspace_id: Any) -> Workspace:
    """Барбер уходит из шопа (D49): доступ закрывается, запись к нему выключается, история остаётся у шопа."""
    from apps.booking.models import Appointment, AppointmentStatus

    workspace = Workspace.objects.select_for_update().filter(pk=workspace_id, shop=shop).first()
    if workspace is None or workspace.owner_id is None:
        raise DomainError("barber_not_found", "Такого барбера в шопе нет", http_status=404)
    if workspace.owner_id == shop.owner_id:
        raise DomainError("cannot_remove_owner", "Владельца шопа убрать нельзя")
    upcoming_statuses = [
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.AWAITING_PAYMENT,
        AppointmentStatus.PAYMENT_REVIEW,
    ]
    with tenant.tenant_context(workspace.id):
        upcoming = Appointment.objects.filter(status__in=upcoming_statuses, start_at__gte=timezone.now()).count()
    if upcoming:
        # Клиенты придут к тому, кого уже нет: сначала пусть барбер перенесёт или отменит записи.
        raise DomainError("has_upcoming", f"У барбера {upcoming} будущих записей: отмените или перенесите их")
    former = workspace.owner_id
    workspace.owner = None
    workspace.status = WorkspaceStatus.STOPPED
    workspace.stopped_at = timezone.now()
    workspace.save(update_fields=["owner", "status", "stopped_at", "updated_at"])
    record_event(
        action="shop.barber_removed",
        actor_telegram_id=actor.telegram_id,
        workspace_id=workspace.id,
        object_type="shop",
        object_id=str(shop.id),
        details={"former_owner": str(former)},
    )
    return workspace


# D52: в цену тарифа шопа входят 5 мастеров, каждый следующий — +35 000 сум в месяц.
# Считается по лимиту мастеров, который покупает владелец.
# shortcut: доплата за мастера — константа, не поле тарифа; вынести в админку, если цена начнёт меняться.
INCLUDED_BARBERS = 5
EXTRA_BARBER_PRICE = Decimal(35000)


def monthly_price(shop: Shop, base: Decimal | None = None) -> Decimal:
    """Сколько шоп платит в месяц: цена тарифа + доплата за мастеров сверх пяти."""
    if base is None:
        owner = owner_workspace(shop)
        plan = (
            owner.plan
            if owner is not None and owner.plan is not None
            else Plan.objects.filter(code=PlanCode.SHOP_1).first()
        )
        base = plan.price if plan is not None else Decimal(0)
    return base + EXTRA_BARBER_PRICE * max(shop.max_barbers - INCLUDED_BARBERS, 0)


def shop_payload(shop: Shop) -> dict[str, Any]:
    """Шоп для кабинета владельца и админки."""
    return {
        "id": str(shop.id),
        "slug": shop.slug,
        "display_name": shop.display_name,
        "description": shop.description,
        "address": shop.address,
        "photo": shop.photo.url if shop.photo else None,
        "max_barbers": shop.max_barbers,
        "monthly_price": str(monthly_price(shop)),
        "barbers_count": shop_barbers(shop),
        "notify_summary": shop.notify_summary,
        "notify_other_bookings": shop.notify_other_bookings,
        "link": shop_link(shop),
        "barbers": [
            {
                "workspace_id": str(workspace.id),
                "display_name": workspace.display_name,
                "slug": workspace.slug,
                "status": workspace.status,
                "is_owner": workspace.owner_id == shop.owner_id,
            }
            for workspace in members(shop)
        ],
    }


@dataclass(frozen=True)
class BarberCard:
    """Барбер в списке шопа: кто свободнее — тот выше (D48)."""

    workspace: Workspace
    from_price: Decimal
    free_slots: int
    photo: str | None
    rating: Any  # RatingSummary | None


def barber_cards(shop: Shop) -> list[BarberCard]:
    """Активные барберы шопа с услугами, по убыванию свободных окон на 7 дней; при равенстве — владелец первым.

    shortcut: окна считаются на лету для каждого барбера; при десятках барберов и большом трафике — кэшировать.
    """
    from apps.booking.services import client_free_starts
    from apps.catalog.services import active_services
    from apps.reviews.services import public_rating

    from .models import WorkspacePhoto

    cards: list[BarberCard] = []
    for workspace in members(shop):
        if workspace.status != WorkspaceStatus.ACTIVE:
            continue
        with tenant.tenant_context(workspace.id):
            services = list(active_services().filter(is_active=True))
            if not services:
                continue  # без услуг записаться нельзя — в списке не показываем
            photo = WorkspacePhoto.objects.first()
            today = timezone.now().astimezone(ZoneInfo(workspace.timezone)).date()
            days = [today + timedelta(days=offset) for offset in range(FREE_SLOT_DAYS)]
            # Свободные окна считаем по самой короткой услуге: столько клиентов барбер ещё может принять.
            shortest = min(services, key=lambda service: service.duration_min)
            free = sum(len(starts) for starts in client_free_starts(workspace, shortest, days).values())
        cards.append(
            BarberCard(
                workspace=workspace,
                from_price=min(service.price for service in services),
                free_slots=free,
                photo=photo.image.url if photo else None,
                rating=public_rating(workspace),
            )
        )
    cards.sort(key=lambda card: -card.free_slots)  # sort стабильный: владелец остаётся первым при равенстве
    return cards
