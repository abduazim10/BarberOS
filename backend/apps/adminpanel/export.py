"""Экспорт данных барбера в Excel (раздел 3.10, решение D31).

Три листа: клиенты, записи, финансы. Файл собирается в памяти и сразу уходит админу
в чат с ботом — на сервере он не сохраняется.
"""

from __future__ import annotations

import io
from zoneinfo import ZoneInfo

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.audit.services import record_event
from apps.booking.models import Appointment
from apps.clients.models import Client
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.finance.models import Expense, MoneyEntry
from apps.identity.models import TelegramUser
from apps.notifications.telegram_api import TelegramTransport, send_document
from apps.workspaces.models import Workspace

MAX_COLUMN_WIDTH = 40


def build_workbook(workspace: Workspace) -> bytes:
    tz = ZoneInfo(workspace.timezone)
    local = lambda moment: moment.astimezone(tz).strftime("%Y-%m-%d %H:%M") if moment else ""  # noqa: E731
    book = Workbook()

    with tenant.tenant_context(workspace.id):
        clients_sheet = book.active
        clients_sheet.title = "Клиенты"
        _rows(
            clients_sheet,
            ["Имя", "Телефон", "Откуда номер", "Telegram", "Заблокирован", "Заметки", "Добавлен"],
            [
                [
                    c.name,
                    c.phone,
                    c.get_phone_source_display() if c.phone_source else "",
                    "да" if c.telegram_user_id else "нет",
                    "да" if c.is_blocked else "нет",
                    c.notes,
                    local(c.created_at),
                ]
                for c in Client.objects.order_by("name")
            ],
        )
        _rows(
            book.create_sheet("Записи"),
            [
                "Начало",
                "Конец",
                "Клиент",
                "Телефон",
                "Услуга",
                "Цена",
                "Статус",
                "Предоплата",
                "Кто записал",
                "Кто отменил",
                "Причина отмены",
                "Оплата",
            ],
            [
                [
                    local(a.start_at),
                    local(a.end_at),
                    a.client.name,
                    a.client.phone,
                    a.service_name,
                    float(a.price),
                    a.get_status_display(),
                    float(a.prepayment_amount) if a.prepayment_amount else "",
                    a.get_created_by_display(),
                    a.get_cancelled_by_display() if a.cancelled_by else "",
                    a.cancel_reason,
                    a.get_payment_method_display() if a.payment_method else "",
                ]
                for a in Appointment.objects.select_related("client").order_by("start_at")
            ],
        )
        money_rows = [
            [
                local(m.occurred_at),
                m.get_kind_display(),
                m.get_method_display(),
                float(m.amount),
                m.appointment.client.name if m.appointment else "",
                m.appointment.service_name if m.appointment else "",
                "",
            ]
            for m in MoneyEntry.objects.select_related("appointment__client").order_by("occurred_at")
        ]
        money_rows += [
            [e.occurred_on.isoformat(), "Расход", e.get_category_display(), -float(e.amount), "", "", e.comment]
            for e in Expense.objects.order_by("occurred_on")
        ]
        _rows(
            book.create_sheet("Финансы"),
            ["Когда", "Операция", "Способ / категория", "Сумма", "Клиент", "Услуга", "Комментарий"],
            sorted(money_rows, key=lambda row: str(row[0])),
        )

    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def send_export(admin: TelegramUser, workspace: Workspace, transport: TelegramTransport | None = None) -> None:
    """Собрать файл и отправить админу в бот. Ошибка Telegram — понятное сообщение в панели."""
    data = build_workbook(workspace)
    filename = f"barberos_{workspace.slug}_{timezone.now():%Y-%m-%d}.xlsx"
    response = send_document(
        admin.telegram_id, filename, data, caption=f"Экспорт: {workspace.display_name}", transport=transport
    )
    if not response.get("ok"):
        raise DomainError("export_not_sent", "Не удалось отправить файл в бот. Откройте чат с ботом и нажмите /start.")
    record_event(
        action="admin.exported",
        actor_telegram_id=admin.telegram_id,
        workspace_id=workspace.id,
        object_type="workspace",
        object_id=str(workspace.id),
        details={"slug": workspace.slug, "bytes": len(data)},
    )


def _rows(sheet, header: list[str], rows: list[list[object]]) -> None:  # type: ignore[no-untyped-def]
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    for index, title in enumerate(header, start=1):
        width = max([len(str(title))] + [len(str(row[index - 1])) for row in rows[:500]])
        sheet.column_dimensions[get_column_letter(index)].width = min(width + 2, MAX_COLUMN_WIDTH)
