"""python manage.py seed_showcase [--reset] — витрина продукта на демо-барбере (только DJANGO_DEBUG=true).

Наполняет барбера demo_barber «живыми» данными, чтобы показать BarberOS целиком:
клиенты (из Telegram и заведённые вручную, с заметками, один заблокирован), ~9 недель
прошедших визитов (оплата наличными и картой, неявки, отмены), записи на ближайшие две недели
(с ответами «Приду» / «Не смогу»), расходы по категориям, оценки и отзывы.

Всё создаётся теми же сервисами, что и в продукте (запись, отметка прихода, оценка), поэтому
финансы, аналитика и история клиента считаются честно. Даты — от сегодняшнего дня, так что
команду можно перезапускать перед каждым показом: --reset удаляет только данные витрины.

Сообщения никому не уходят: демо-клиенты помечены «бот заблокирован», а уведомления, которые
сервисы ставят в очередь по ходу наполнения, удаляются в той же транзакции.
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import IntegrityError, transaction
from django.db.models import Min, Q
from django.utils import timezone

from apps.booking.models import (
    Appointment,
    AppointmentEvent,
    AppointmentEventType,
    ClientReply,
    Party,
    PaymentMethod,
)
from apps.booking.services import (
    cancel_appointment,
    create_appointment,
    mark_attendance,
    record_client_reply,
    timing_of,
)
from apps.catalog.models import Service
from apps.clients.models import Client, CreatedBy, PhoneSource
from apps.core import tenant
from apps.core.exceptions import DomainError
from apps.finance.models import Expense, ExpenseCategory, MoneyEntry
from apps.identity.models import TelegramUser
from apps.notifications.models import Notification
from apps.reviews.models import Review
from apps.reviews.services import add_review_text, rate_visit
from apps.schedule.models import WorkPattern
from apps.workspaces.models import Workspace

SLUG = "demo_barber"
# Демо-клиенты из Telegram: свой диапазон ID, «бот заблокирован» — им ничего не отправляется.
FIRST_TELEGRAM_ID = 990_200_000_001
LAST_TELEGRAM_ID = 990_200_999_999
# Демо-клиенты, заведённые вручную, узнаются по префиксу телефона.
MANUAL_PHONE_PREFIX = "+99899000"
PAST_DAYS = 63
FUTURE_DAYS = 13

TELEGRAM_CLIENTS = [
    # имя, язык, «вес» — как часто ходит (постоянные клиенты чаще)
    ("Азиз Каримов", "uz", 9),
    ("Жасур Тошматов", "uz", 8),
    ("Тимур Ахмедов", "ru", 8),
    ("Бекзод Юсупов", "uz", 7),
    ("Шерзод Рахимов", "uz", 6),
    ("Дилшод Назаров", "uz", 6),
    ("Санжар Мирзаев", "uz", 5),
    ("Дмитрий Ким", "ru", 5),
    ("Отабек Хасанов", "uz", 5),
    ("Фаррух Исмоилов", "uz", 4),
    ("Артём Пак", "ru", 4),
    ("Улугбек Саидов", "uz", 4),
    ("Сардор Алиев", "uz", 3),
    ("Камрон Турсунов", "uz", 3),
    ("Никита Цой", "ru", 3),
    ("Ислом Абдуллаев", "uz", 2),
    ("Достон Эргашев", "uz", 2),
    ("Максим Ли", "ru", 2),
    ("Шахзод Норматов", "uz", 1),
    ("Эльдор Хамидов", "uz", 1),
    ("Мухаммад Собиров", "uz", 1),
    ("Акмал Расулов", "uz", 1),
]
# Заметки барбера о постоянных клиентах из Telegram.
TELEGRAM_NOTES = {
    "Тимур Ахмедов": "Фейд 0,5 по бокам, сверху ножницами. Кофе без сахара",
    "Дмитрий Ким": "Борода — форма покороче, без бритья шеи",
}
# Остальная клиентская база — заходят время от времени. Сочетания имён и фамилий детерминированы,
# чтобы витрина пересоздавалась одинаковой.
EXTRA_FIRST_NAMES = [
    "Алишер",
    "Бахтиёр",
    "Жамшид",
    "Ильхом",
    "Мирзо",
    "Нодир",
    "Олим",
    "Равшан",
    "Сайёд",
    "Тохир",
    "Умид",
    "Хуршид",
    "Шавкат",
    "Элёр",
    "Юсуф",
    "Азамат",
    "Баходир",
    "Даврон",
    "Зафар",
    "Комил",
]
EXTRA_LAST_NAMES = [
    "Абдуллаев",
    "Валиев",
    "Ганиев",
    "Каримов",
    "Латипов",
    "Мамадалиев",
    "Нуриддинов",
    "Одилов",
    "Пулатов",
    "Раджабов",
    "Султанов",
    "Турсунов",
    "Усмонов",
    "Файзуллаев",
    "Хакимов",
    "Юлдашев",
]
EXTRA_CLIENTS_COUNT = 48
# Один человек не стрижётся чаще, чем раз в столько дней (постоянные — чаще остальных).
REGULAR_GAP_DAYS = 10
OCCASIONAL_GAP_DAYS = 16
KID_GAP_DAYS = 21
MANUAL_CLIENTS = [
    # имя, заметка барбера, «вес»
    ("Рустам (звонит по телефону)", "Записывается только звонком, Telegram нет", 4),
    ("Бобур ака", "Любит покороче на висках, машинка 1,5", 3),
    ("Анвар", "Чувствительная кожа — без лосьона после бритья", 2),
    ("Георгий", "", 2),
    ("Сын Азиза, Амир", "Детская стрижка, приходит с папой", 2),
    ("Шохрух", "Дважды не пришёл без предупреждения", 1),  # все его визиты — неявки, в конце блокируем
]
SERVICE_WEIGHTS = {"Стрижка": 50, "Стрижка + борода": 30, "Оформление бороды": 12, "Детская стрижка": 8}
REVIEW_TEXTS = [
    "Лучший барбер в Чиланзаре, хожу уже полгода",
    "Всё чётко, по времени, без ожидания",
    "Zo‘r barber, hammasi yoqdi!",
    "Удобно записываться прямо в Telegram, напоминание очень помогает",
    "Борода как на картинке, спасибо",
    "Juda yaxshi, yana kelaman",
    "Аккуратно и быстро. Рекомендую",
    "Атмосфера отличная, кофе вкусный",
    "Sifatli xizmat, rahmat!",
    "Немного задержался с предыдущим клиентом, но результат отличный",
]
BARBER_CANCEL_REASONS = ["Заболел, перенесём на другой день", "Срочно уехал, извините", "Отключили свет в студии"]
CLIENT_CANCEL_REASONS = ["", "Не успеваю с работы", "Уезжаю в командировку"]


@dataclass
class Slot:
    start: datetime
    service: Service


class Command(BaseCommand):
    help = "Наполнить демо-барбера данными для показа продукта (только DEBUG)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--reset", action="store_true", help="Удалить данные витрины и создать заново")
        parser.add_argument("--seed", type=int, default=2026, help="Зерно случайных чисел")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Только в режиме отладки (DJANGO_DEBUG=true)")
        workspace = Workspace.objects.select_related("owner").filter(slug=SLUG).first()
        if workspace is None:
            raise CommandError("Нет демо-барбера — сначала python manage.py seed_demo")
        with transaction.atomic(), tenant.tenant_context(workspace.id):
            if options["reset"]:
                self.stdout.write(f"Удалено: {_reset(workspace)}")
            elif _seeded_clients().exists():
                raise CommandError("Витрина уже наполнена — добавьте --reset, чтобы создать заново")
            # Повторяемые демо-данные, не криптография.
            summary = Showcase(workspace, random.Random(options["seed"])).build()  # noqa: S311
        self.stdout.write("Готово: " + ", ".join(f"{name} {count}" for name, count in summary.items()))


def _extra_clients() -> list[tuple[str, str, int]]:
    names = [f"{first} {last}" for last in EXTRA_LAST_NAMES for first in EXTRA_FIRST_NAMES]
    random.Random(17).shuffle(names)  # noqa: S311 — повторяемые демо-данные
    taken = {name for name, _, _ in TELEGRAM_CLIENTS}
    picked = [name for name in names if name not in taken][:EXTRA_CLIENTS_COUNT]
    return [(name, "uz", 2 if index % 3 == 0 else 1) for index, name in enumerate(picked)]


def _seeded_clients() -> Any:
    return Client.objects.filter(
        Q(telegram_user__telegram_id__gte=FIRST_TELEGRAM_ID, telegram_user__telegram_id__lte=LAST_TELEGRAM_ID)
        | Q(telegram_user__isnull=True, phone__startswith=MANUAL_PHONE_PREFIX)
    )


def _reset(workspace: Workspace) -> dict[str, int]:
    clients = list(_seeded_clients().values_list("id", flat=True))
    appointments = list(Appointment.objects.filter(client_id__in=clients).values_list("id", flat=True))
    counts = {
        "notifications": Notification.objects.filter(appointment_id__in=appointments).delete()[0],
        "reviews": Review.objects.filter(appointment_id__in=appointments).delete()[0],
        "money": MoneyEntry.objects.filter(appointment_id__in=appointments).delete()[0],
        "events": AppointmentEvent.objects.filter(appointment_id__in=appointments).delete()[0],
        "appointments": Appointment.objects.filter(id__in=appointments).delete()[0],
        "clients": Client.objects.filter(id__in=clients).delete()[0],
        "expenses": Expense.objects.filter(comment__startswith="[демо]").delete()[0],
    }
    counts["telegram_users"] = TelegramUser.objects.filter(
        telegram_id__gte=FIRST_TELEGRAM_ID, telegram_id__lte=LAST_TELEGRAM_ID
    ).delete()[0]
    return counts


class Showcase:
    def __init__(self, workspace: Workspace, rng: random.Random) -> None:
        self.workspace = workspace
        self.rng = rng
        self.tz = ZoneInfo(workspace.timezone)
        self.now = timezone.now()
        self.today = self.now.astimezone(self.tz).date()
        self.started_at = self.now
        self.services = {service.name: service for service in Service.objects.filter(archived_at__isnull=True)}
        self.patterns = {pattern.weekday: pattern for pattern in WorkPattern.objects.all()}
        self.appointment_ids: list[Any] = []
        self.visit_days: defaultdict[Any, list[date]] = defaultdict(list)
        self.tomorrow_replies = 0
        self.reply_day: date | None = None  # ближайший день с записями
        self.counts = {"clients": 0, "past_visits": 0, "upcoming": 0, "reviews": 0, "expenses": 0}

    # --- Сборка ---------------------------------------------------------------------------

    def build(self) -> dict[str, int]:
        if not self.services or not self.patterns:
            raise CommandError("У демо-барбера нет услуг или графика — запустите seed_demo")
        self.clients = self._clients()
        for day in (self.today - timedelta(days=offset) for offset in range(PAST_DAYS, 0, -1)):
            for slot in self._day_slots(day, self._past_load(day)):
                self._past_visit(slot)
        for day in (self.today + timedelta(days=offset) for offset in range(1, FUTURE_DAYS + 1)):
            load = max(0.85 - 0.06 * (day - self.today).days, 0.2)
            for slot in self._day_slots(day, load):
                self._upcoming(slot)
        self._expenses()
        self._backdate_clients()
        self._drop_queued_notifications()
        return self.counts

    # --- Клиенты ----------------------------------------------------------------------------

    def _clients(self) -> list[tuple[Client, int]]:
        clients = []
        for index, (name, language, weight) in enumerate(TELEGRAM_CLIENTS + _extra_clients()):
            user = TelegramUser.objects.create(
                telegram_id=FIRST_TELEGRAM_ID + index,
                first_name=name.split()[0],
                last_name=name.split()[-1],
                language=language,
                phone=f"+99890{7000000 + index * 3719:07d}",
                phone_verified_at=self.now,
                language_chosen_at=self.now,
                bot_blocked_at=self.now,  # демо-человек: бот ему ничего не отправляет
            )
            client = Client.objects.create(
                telegram_user=user,
                name=name,
                phone=user.phone,
                phone_source=PhoneSource.TELEGRAM,
                created_by=CreatedBy.CLIENT,
                notes=TELEGRAM_NOTES.get(name, ""),
            )
            clients.append((client, weight))
        for index, (name, notes, weight) in enumerate(MANUAL_CLIENTS):
            client = Client.objects.create(
                name=name,
                phone=f"{MANUAL_PHONE_PREFIX}{index * 137 + 1001:04d}",
                phone_source=PhoneSource.BARBER,
                created_by=CreatedBy.BARBER,
                notes=notes,
            )
            clients.append((client, weight))
        self.counts["clients"] = len(clients)
        return clients

    def _pick_client(self, service: Service, day: date) -> Client | None:
        """Клиент, которому по-человечески пора стричься в этот день; None — свободных нет."""
        if service.name == "Детская стрижка" and self.rng.random() < 0.6:
            kid = next(client for client, _ in self.clients if client.name.startswith("Сын Азиза"))
            if self._due(kid, day, KID_GAP_DAYS):
                return kid
        candidates = [
            (client, weight)
            for client, weight in self.clients
            if self._due(client, day, REGULAR_GAP_DAYS if weight >= 5 else OCCASIONAL_GAP_DAYS)
            and not (client.name == "Шохрух" and len(self.visit_days[client.id]) >= 2)
        ]
        if not candidates:
            return None
        return self.rng.choices([c for c, _ in candidates], weights=[w for _, w in candidates])[0]

    def _due(self, client: Client, day: date, gap: int) -> bool:
        return all(abs((day - other).days) >= gap for other in self.visit_days[client.id])

    # --- Расписание -----------------------------------------------------------------------

    def _past_load(self, day: date) -> float:
        """Загрузка растёт от 45 % девять недель назад до 80 % на последней неделе — видно рост в аналитике."""
        progress = 1 - (self.today - day).days / PAST_DAYS
        return 0.45 + 0.35 * progress

    def _day_slots(self, day: date, load: float) -> list[Slot]:
        pattern = self.patterns.get(day.weekday())
        if pattern is None:
            return []
        cursor = datetime.combine(day, pattern.start_time, tzinfo=self.tz)
        day_end = datetime.combine(day, pattern.end_time, tzinfo=self.tz)
        pause = (
            (
                datetime.combine(day, pattern.break_start, tzinfo=self.tz),
                datetime.combine(day, pattern.break_end, tzinfo=self.tz),
            )
            if pattern.break_start and pattern.break_end
            else None
        )
        names = list(SERVICE_WEIGHTS)
        slots = []
        while cursor < day_end:
            if self.rng.random() > load:
                cursor += timedelta(minutes=30)  # свободное окно
                continue
            service = self.services.get(self.rng.choices(names, weights=list(SERVICE_WEIGHTS.values()))[0])
            if service is None:
                break
            blocked_from, blocked_to = timing_of(service).blocked(cursor)
            if pause and blocked_from < pause[1] and blocked_to > pause[0]:
                cursor = pause[1]
                continue
            if blocked_to > day_end:
                break
            slots.append(Slot(cursor, service))
            cursor = blocked_to
        return slots

    # --- Прошедшие визиты -----------------------------------------------------------------

    def _past_visit(self, slot: Slot) -> None:
        client = self._pick_client(slot.service, slot.start.astimezone(self.tz).date())
        if client is None:
            return
        roll = self.rng.random()
        outcome = "completed" if roll < 0.86 else "no_show" if roll < 0.91 else "cancelled"
        if client.name == "Шохрух":
            outcome = "no_show"
        try:
            with transaction.atomic():  # точка сохранения: занятое время просто пропускаем
                appointment = self._create_in_past(slot, client, outcome)
        except (DomainError, IntegrityError):
            return
        self.visit_days[client.id].append(slot.start.astimezone(self.tz).date())
        self.counts["past_visits"] += 1
        if outcome == "completed" and client.telegram_user_id and self.rng.random() < 0.3:
            self._review(appointment)

    def _create_in_past(self, slot: Slot, client: Client, outcome: str) -> Appointment:
        # Сервис записи не пускает в прошлое — создаём на свободное будущее время и переносим.
        appointment = create_appointment(
            workspace=self.workspace,
            client=client,
            service=slot.service,
            start_at=self._staging_start(),
            by=Party.BARBER,
            actor_telegram_id=None,
        )
        self.appointment_ids.append(appointment.id)
        if outcome == "cancelled":
            by_barber = self.rng.random() < 0.3
            appointment = cancel_appointment(
                appointment,
                by=Party.BARBER if by_barber else Party.CLIENT,
                reason=self.rng.choice(BARBER_CANCEL_REASONS if by_barber else CLIENT_CANCEL_REASONS),
                actor_telegram_id=None,
            )
        timing = timing_of(slot.service)
        start, end = timing.visit(slot.start)
        blocked_from, blocked_to = timing.blocked(slot.start)
        booked_at = slot.start - timedelta(days=self.rng.randint(1, 6), hours=self.rng.randint(0, 10))
        Appointment.objects.filter(pk=appointment.pk).update(
            start_at=start,
            end_at=end,
            blocked_from=blocked_from,
            blocked_to=blocked_to,
            created_at=booked_at,
            created_by=self._created_by(client),
            cancelled_at=booked_at + timedelta(hours=self.rng.randint(2, 20)) if outcome == "cancelled" else None,
        )
        AppointmentEvent.objects.filter(appointment=appointment, event=AppointmentEventType.CREATED).update(
            created_at=booked_at
        )
        if outcome == "cancelled":
            return appointment
        appointment = mark_attendance(
            Appointment.objects.get(pk=appointment.pk),
            came=outcome == "completed",
            payment_method=self.rng.choice([PaymentMethod.CASH] * 11 + [PaymentMethod.CARD] * 9),
            actor_telegram_id=None,
        )
        marked_at = end + timedelta(minutes=self.rng.randint(3, 40))
        replied = client.telegram_user_id is not None and self.rng.random() < 0.7
        Appointment.objects.filter(pk=appointment.pk).update(
            attendance_marked_at=marked_at,
            updated_at=marked_at,
            client_reply=ClientReply.COMING if replied else "",
            client_replied_at=start - timedelta(hours=self.rng.randint(18, 23)) if replied else None,
        )
        MoneyEntry.objects.filter(appointment=appointment).update(occurred_at=marked_at)
        AppointmentEvent.objects.filter(appointment=appointment, event=AppointmentEventType.ATTENDANCE_MARKED).update(
            created_at=marked_at
        )
        appointment.attendance_marked_at = marked_at
        return appointment

    def _staging_start(self) -> datetime:
        """Временное время в будущем (рабочий день через ~4 месяца, до открытия): там всегда свободно."""
        day = self.today + timedelta(days=120)
        while day.weekday() not in self.patterns:
            day += timedelta(days=1)
        return datetime.combine(day, time(7), tzinfo=self.tz)

    def _created_by(self, client: Client) -> Party:
        if client.telegram_user_id and self.rng.random() < 0.85:
            return Party.CLIENT  # клиент записался сам через бота
        return Party.BARBER

    def _review(self, appointment: Appointment) -> None:
        rating = self.rng.choices([5, 4, 3], weights=[80, 16, 4])[0]
        review = rate_visit(appointment, rating)
        written_at = (appointment.attendance_marked_at or self.now) + timedelta(
            hours=1, minutes=self.rng.randint(0, 180)
        )
        if self.rng.random() < 0.55:
            review = add_review_text(review, self.rng.choice(REVIEW_TEXTS))
        Review.objects.filter(pk=review.pk).update(
            created_at=written_at, text_added_at=written_at if review.text else None
        )
        self.counts["reviews"] += 1

    # --- Будущие записи ---------------------------------------------------------------------

    def _upcoming(self, slot: Slot) -> None:
        client = self._pick_client(slot.service, slot.start.astimezone(self.tz).date())
        if client is None or client.name == "Шохрух":
            return  # он заблокирован — в будущем его записей нет
        try:
            with transaction.atomic():
                appointment = create_appointment(
                    workspace=self.workspace,
                    client=client,
                    service=slot.service,
                    start_at=slot.start,
                    by=Party.BARBER,
                    actor_telegram_id=None,
                )
                booked_at = min(self.now - timedelta(hours=self.rng.randint(1, 72)), slot.start)
                Appointment.objects.filter(pk=appointment.pk).update(
                    created_at=booked_at, created_by=self._created_by(client)
                )
        except (DomainError, IntegrityError):
            return
        self.appointment_ids.append(appointment.id)
        self.visit_days[client.id].append(slot.start.astimezone(self.tz).date())
        self.counts["upcoming"] += 1
        # Клиенты ближайшего рабочего дня (обычно завтра; если завтра выходной — следующего)
        # уже получили «Получится прийти?»: второй ответил «Не смогу», остальные в основном — «Приду».
        day = slot.start.astimezone(self.tz).date()
        self.reply_day = self.reply_day or day  # слоты идут по дням, первый — ближайший
        if day == self.reply_day and client.telegram_user_id:
            self.tomorrow_replies += 1
            coming = self.tomorrow_replies != 2
            if not coming or self.rng.random() < 0.8:
                record_client_reply(Appointment.objects.get(pk=appointment.pk), coming=coming, actor_telegram_id=None)

    # --- Расходы ----------------------------------------------------------------------------

    def _expenses(self) -> None:
        first = (self.today - timedelta(days=PAST_DAYS)).replace(day=1)
        month = first
        items: list[tuple[date, ExpenseCategory, int, str]] = []
        while month <= self.today:
            items += [
                (month, ExpenseCategory.RENT, 2_500_000, "Аренда студии"),
                (month + timedelta(days=4), ExpenseCategory.ADS, 600_000, "Реклама в Instagram"),
                (month + timedelta(days=9), ExpenseCategory.SUPPLIES, 320_000, "Шампунь, воск, лосьоны"),
                (month + timedelta(days=19), ExpenseCategory.SUPPLIES, 180_000, "Лезвия, салфетки"),
                (month + timedelta(days=14), ExpenseCategory.OTHER, 150_000, "Кофе и вода для клиентов"),
            ]
            month = (month + timedelta(days=32)).replace(day=1)
        items.append((self.today - timedelta(days=24), ExpenseCategory.TOOLS, 1_450_000, "Новая машинка Wahl"))
        for occurred_on, category, amount, comment in items:
            if first <= occurred_on <= self.today:
                Expense.objects.create(
                    amount=Decimal(amount), category=category, occurred_on=occurred_on, comment=f"[демо] {comment}"
                )
                self.counts["expenses"] += 1

    # --- Последние штрихи -------------------------------------------------------------------

    def _backdate_clients(self) -> None:
        """«Клиент с …» — с даты его первой записи, а не с момента наполнения."""
        first_booked = dict(
            Appointment.objects.filter(id__in=self.appointment_ids)
            .values("client_id")
            .annotate(first=Min("created_at"))
            .values_list("client_id", "first")
        )
        for client, _ in self.clients:
            joined = first_booked.get(client.id, self.now - timedelta(days=PAST_DAYS + 5))
            Client.objects.filter(pk=client.pk).update(created_at=joined)
        blocked = next(client for client, _ in self.clients if client.name == "Шохрух")
        Client.objects.filter(pk=blocked.pk).update(is_blocked=True, blocked_at=self.now - timedelta(days=3))

    def _drop_queued_notifications(self) -> None:
        """Всё, что сервисы поставили в очередь при наполнении, — не настоящие события: удаляем."""
        owner = self.workspace.owner
        if owner is None:
            raise CommandError("У витрины нет владельца")
        Notification.objects.filter(created_at__gte=self.started_at).filter(
            Q(appointment_id__in=self.appointment_ids)
            | Q(chat_id__gte=FIRST_TELEGRAM_ID, chat_id__lte=LAST_TELEGRAM_ID)
            | Q(chat_id=owner.telegram_id)
        ).delete()
