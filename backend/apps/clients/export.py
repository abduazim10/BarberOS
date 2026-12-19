"""База клиентов в Excel (раздел 3.16, п. 7): барбер — свою, владелец шопа — весь шоп.

Файл собирается в памяти и сразу уходит в чат с ботом тому, кто его запросил.
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import Count, Max
from django.utils import timezone
from openpyxl import Workbook

from apps.adminpanel.export import _rows as write_sheet
from apps.audit.services import record_event
from apps.booking.models import Appointment, AppointmentStatus
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.identity.models import TelegramUser
from apps.notifications.telegram_api import TelegramTransport, send_document
from apps.workspaces.models import Workspace

from .models import Client

# shortcut: список «весь шоп» в приложении — до 1000 строк; больше — только Excel.
SHOP_LIST_LIMIT = 1000


def client_rows(workspaces: Iterable[Workspace]) -> list[dict[str, Any]]:
    """Клиенты кабинетов: имя, телефон, визитов, последний визит. Каждый кабинет — в своём контексте изоляции."""
    rows: list[dict[str, Any]] = []
    for workspace in workspaces:
        tz = ZoneInfo(workspace.timezone)
        with tenant.tenant_context(workspace.id):
            visits = {
                row["client_id"]: row
                for row in Appointment.objects.filter(status=AppointmentStatus.COMPLETED)
                .values("client_id")
                .annotate(count=Count("id"), last=Max("start_at"))
            }
            for client in Client.objects.order_by("name"):
                visit = visits.get(client.id)
                rows.append(
                    {
                        "barber": workspace.display_name,
                        "workspace_id": str(workspace.id),
                        "id": str(client.id),
                        "name": client.name,
                        "phone": client.phone,
                        "visits": visit["count"] if visit else 0,
                        "last_visit": visit["last"].astimezone(tz).date().isoformat() if visit else None,
                        "is_blocked": client.is_blocked,
                        "notes": client.notes,
                        "created": client.created_at.astimezone(tz).date().isoformat(),
                    }
                )
    return rows


def clients_workbook(rows: list[dict[str, Any]], *, with_barber: bool) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Клиенты"
    header = ["Имя", "Телефон", "Визитов", "Последний визит", "Заблокирован", "Заметки", "Добавлен"]
    data = [
        [
            row["name"],
            row["phone"],
            row["visits"],
            row["last_visit"] or "",
            "да" if row["is_blocked"] else "нет",
            row["notes"],
            row["created"],
        ]
        for row in rows
    ]
    if with_barber:
        header.insert(0, "Барбер")
        data = [[row["barber"], *line] for row, line in zip(rows, data, strict=True)]
    write_sheet(sheet, header, data)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def send_clients_export(
    user: TelegramUser,
    workspaces: list[Workspace],
    *,
    name: str,
    with_barber: bool,
    transport: TelegramTransport | None = None,
) -> int:
    """Отправить Excel с базой в чат с ботом. Возвращает число клиентов в файле."""
    rows = client_rows(workspaces)
    data = clients_workbook(rows, with_barber=with_barber)
    filename = f"barberos_clients_{name}_{timezone.now():%Y-%m-%d}.xlsx"
    response = send_document(user.telegram_id, filename, data, caption=f"Клиенты: {len(rows)}", transport=transport)
    if not response.get("ok"):
        raise DomainError("export_not_sent", "Не удалось отправить файл в бот. Откройте чат с ботом и нажмите /start.")
    record_event(
        action="clients.exported",
        actor_telegram_id=user.telegram_id,
        workspace_id=workspaces[0].id if len(workspaces) == 1 else None,
        object_type="clients",
        object_id=name,
        details={"clients": len(rows), "workspaces": len(workspaces)},
    )
    return len(rows)
