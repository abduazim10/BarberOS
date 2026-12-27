from __future__ import annotations

from uuid import uuid4

from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import BaseModel, TenantModel


class WorkspaceStatus(models.TextChoices):
    PENDING_ACTIVATION = "pending_activation", "Ожидает активации"
    ACTIVE = "active", "Активен"
    STOPPED = "stopped", "Остановлен"
    PENDING_DELETION = "pending_deletion", "Ожидает удаления"


# Статусы, при которых кабинет барбера работает (остановленный — нет, раздел 3.11).
WORKING_STATUSES = frozenset({WorkspaceStatus.PENDING_ACTIVATION, WorkspaceStatus.ACTIVE})

slug_validator = RegexValidator(r"^[a-z0-9][a-z0-9_]{2,31}$", "Только латиница, цифры и _, от 3 до 32 символов")


class PlanCode(models.TextChoices):
    """Тариф задаёт и сферу (D71): барберам — «Ночь» и «День», мастерам и салонам — «Рассвет» и «Нюд»."""

    TARIFF_1 = "TARIFF_1", "Барбер"
    TARIFF_2 = "TARIFF_2", "Барбер с предоплатой"
    MASTER_1 = "MASTER_1", "Мастер"
    MASTER_2 = "MASTER_2", "Мастер с предоплатой"
    SHOP_1 = "SHOP_1", "Барбершоп"
    SHOP_2 = "SHOP_2", "Барбершоп с предоплатой"
    SALON_1 = "SALON_1", "Салон"


# Тарифы команды (D46): только для шопа и салона, у одиночного мастера — остальные.
SHOP_PLAN_CODES = frozenset({PlanCode.SHOP_1, PlanCode.SHOP_2, PlanCode.SALON_1})
# Сфера красоты; остальные тарифы — барберские (D71).
SALON_PLAN_CODES = frozenset({PlanCode.MASTER_1, PlanCode.MASTER_2, PlanCode.SALON_1})


class Plan(BaseModel):
    """Тариф подписки (раздел 1.4). Отличаются только предоплатой; цену задаёт админ."""

    code = models.CharField(max_length=16, choices=PlanCode.choices, unique=True)
    name = models.CharField(max_length=64)
    price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    has_prepayment = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"Plan({self.code})"


DEFAULT_PAYMENT_WINDOW_MIN = 20


class Theme(models.TextChoices):
    """Интерфейс Mini App (D62): выбирает мастер, видят он и все его клиенты."""

    NIGHT = "night", "Ночь"
    DAY = "day", "День"
    DAWN = "dawn", "Рассвет"
    NUDE = "nude", "Нюд"


# Интерфейсы для салонов красоты; остальные — для барберов.
SALON_THEMES = frozenset({Theme.DAWN, Theme.NUDE})

# Адреса, которые нельзя занять: страница мастера живёт на barberos.uz/<адрес>, а эти пути
# заняты самим сервисом (Mini App, API, файлы) или могут понадобиться сайту (D44).
RESERVED_SLUGS = frozenset(
    {
        "admin",
        "api",
        "app",
        "apps",
        "assets",
        "barber",
        "barbers",
        "blog",
        "bot",
        "docs",
        "health",
        "help",
        "login",
        "media",
        "pricing",
        "privacy",
        "robots",
        "sitemap",
        "static",
        "support",
        "telegram",
        "terms",
        "uz",
        "ru",
        "www",
    }
)


def shop_photo_path(instance: Shop, filename: str) -> str:
    return f"shops/{instance.id}/{uuid4().hex}.jpg"


class Shop(BaseModel):
    """Барбершоп (раздел 3.16, D45): владелец и несколько барберов.

    Каждый барбер шопа — обычный Workspace со ссылкой на шоп, поэтому изоляция данных не меняется.
    Подписка шопа живёт в кабинете владельца и копируется всем барберам шопа (D46).
    """

    owner = models.OneToOneField("identity.TelegramUser", on_delete=models.PROTECT, related_name="owned_shop")
    slug = models.CharField(max_length=32, validators=[slug_validator])
    display_name = models.CharField(max_length=128)
    description = models.CharField(max_length=1000, blank=True)
    address = models.CharField(max_length=255, blank=True)
    # Обложка страницы шопа или салона (D62).
    photo = models.ImageField(upload_to=shop_photo_path, blank=True)
    max_barbers = models.PositiveSmallIntegerField(default=5)
    notify_summary = models.BooleanField(default=True)
    notify_other_bookings = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("slug"), name="shop_slug_unique_ci"),
            models.CheckConstraint(
                condition=models.Q(slug__regex=r"^[a-z0-9][a-z0-9_]{2,31}$"), name="shop_slug_format"
            ),
            models.CheckConstraint(
                condition=models.Q(max_barbers__gte=1, max_barbers__lte=100), name="shop_max_barbers_range"
            ),
        ]

    def __str__(self) -> str:
        return f"Shop({self.slug})"


class PayType(models.TextChoices):
    """Как владелец шопа платит мастеру (D57)."""

    NONE = "", "Не задано"
    PERCENT = "percent", "Процент от выручки"
    FIXED = "fixed", "Фиксированная сумма в месяц"


class Workspace(BaseModel):
    """Рабочее пространство одного барбера — граница изоляции данных (tenant).

    Сама таблица не под RLS: по ней определяется роль и открывается страница барбера по slug.
    Под RLS — все таблицы с полем workspace_id (TenantModel).
    """

    # Пусто, только если барбер ушёл из шопа (D49): кабинет и история остаются у шопа.
    owner = models.OneToOneField(
        "identity.TelegramUser", null=True, blank=True, on_delete=models.PROTECT, related_name="workspace"
    )
    shop = models.ForeignKey(Shop, null=True, blank=True, on_delete=models.PROTECT, related_name="workspaces")
    slug = models.CharField(max_length=32, validators=[slug_validator])
    display_name = models.CharField(max_length=128)
    status = models.CharField(
        max_length=24, choices=WorkspaceStatus.choices, default=WorkspaceStatus.PENDING_ACTIVATION
    )
    # Профиль и место работы (раздел 3.2 спецификации). Барбер заполняет их в кабинете.
    description = models.CharField(max_length=1000, blank=True)
    place_description = models.CharField(max_length=1000, blank=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    # «Что ждёт на месте»: Wi-Fi, чай, где подождать. Попадает в напоминание за 2 часа (D38).
    arrival_note = models.CharField(max_length=500, blank=True)
    timezone = models.CharField(max_length=64, default="Asia/Tashkent")
    currency = models.CharField(max_length=3, default="UZS")
    active_until = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    # Тариф выбирает админ при активации (этап 9). Пока не выбран — работает как тариф 1.
    plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # Карта для предоплаты (раздел 3.5). Её видят клиенты, поэтому это не секрет,
    # но в журнале номер хранится только маскированным.
    card_number = models.CharField(max_length=16, blank=True)
    card_holder = models.CharField(max_length=64, blank=True)
    # Сколько минут клиент держит время, пока оплачивает (меняет админ для каждого барбера, D6).
    payment_window_min = models.PositiveSmallIntegerField(default=DEFAULT_PAYMENT_WINDOW_MIN)
    # Оплата мастера в барбершопе (D57): задаёт владелец шопа. Процент — от выручки мастера.
    pay_type = models.CharField(max_length=8, choices=PayType.choices, blank=True, default=PayType.NONE)
    pay_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    # Пусто — мастер ещё не выбирал: кабинет предложит выбор при первом входе,
    # клиенты видят первый интерфейс его сферы (D62, D71).
    theme = models.CharField(max_length=8, choices=Theme.choices, blank=True, default="")

    @property
    def is_shop_owner(self) -> bool:
        return self.shop is not None and self.owner_id is not None and self.shop.owner_id == self.owner_id

    @property
    def is_salon(self) -> bool:
        return self.plan is not None and self.plan.code in SALON_PLAN_CODES

    @property
    def chosen_theme(self) -> str:
        """Выбранный интерфейс. Пусто — не выбран или остался от другой сферы после смены тарифа (D71)."""
        return self.theme if self.theme and (self.theme in SALON_THEMES) == self.is_salon else ""

    @property
    def shown_theme(self) -> str:
        return self.chosen_theme or (Theme.DAWN if self.is_salon else Theme.NIGHT)

    @property
    def has_prepayment(self) -> bool:
        """Предоплата работает: тариф 2 и указана карта, на которую переводить."""
        return bool(self.plan and self.plan.has_prepayment and self.card_number)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("slug"), name="workspace_slug_unique_ci"),
            models.CheckConstraint(
                condition=models.Q(slug__regex=r"^[a-z0-9][a-z0-9_]{2,31}$"), name="workspace_slug_format"
            ),
            # Точка на карте задаётся целиком: либо обе координаты, либо ни одной.
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True, longitude__isnull=True)
                | models.Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180),
                name="workspace_coordinates_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(payment_window_min__gte=5, payment_window_min__lte=1440),
                name="workspace_payment_window_range",
            ),
        ]

    def __str__(self) -> str:
        return f"Workspace({self.slug})"


class InviteKind(models.TextChoices):
    BARBER = "barber", "Барбер"
    MASTER = "master", "Мастер"
    SHOP = "shop", "Барбершоп"
    SALON = "salon", "Салон"


# Приглашения, по которым открывают команду, а не кабинет одного мастера.
TEAM_INVITES = frozenset({InviteKind.SHOP, InviteKind.SALON})
# С каким тарифом начинается пробный период (D51, D71).
TRIAL_PLANS = {
    InviteKind.BARBER: PlanCode.TARIFF_1,
    InviteKind.MASTER: PlanCode.MASTER_1,
    InviteKind.SHOP: PlanCode.SHOP_1,
    InviteKind.SALON: PlanCode.SALON_1,
}


class Invite(BaseModel):
    """Одноразовое приглашение барбера (раздел 3.2 спецификации).

    Админ создаёт приглашение и отправляет ссылку t.me/<бот>?start=inv_<токен>.
    В БД хранится только SHA-256 токена — утечка базы не даёт рабочих ссылок.
    Виды «Барбершоп» и «Салон» делают открывшего владельцем новой команды; приглашение с shop —
    барбером в существующий шоп (раздел 3.16).
    """

    token_hash = models.CharField(max_length=64, unique=True)
    kind = models.CharField(max_length=16, choices=InviteKind.choices, default=InviteKind.BARBER)
    max_barbers = models.PositiveSmallIntegerField(null=True, blank=True)
    shop = models.ForeignKey(Shop, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    created_by_telegram_id = models.BigIntegerField(null=True, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    used_by = models.ForeignKey(
        "identity.TelegramUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    workspace = models.ForeignKey(Workspace, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    def __str__(self) -> str:
        return f"Invite({self.id})"


def workspace_photo_path(instance: WorkspacePhoto, filename: str) -> str:
    # Имя файла случайное: исходное имя от пользователя не используем.
    return f"workspaces/{instance.workspace_id}/{instance.id}.jpg"


class WorkspacePhoto(TenantModel):
    """Фото барбера или его места работы. Первое по порядку — обложка в карточке."""

    image = models.ImageField(upload_to=workspace_photo_path)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta(TenantModel.Meta):
        ordering = ["sort_order", "created_at"]

    def __str__(self) -> str:
        return f"WorkspacePhoto({self.id})"


class BookingSettings(TenantModel):
    """Правила записи барбера (раздел 4.1 спецификации)."""

    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="+")
    slot_step_min = models.PositiveSmallIntegerField(default=15)
    min_lead_min = models.PositiveIntegerField(default=60)
    max_advance_days = models.PositiveSmallIntegerField(default=30)
    # Через сколько недель после визита бот напишет клиенту «Пора подстричься?» (D61); 0 — не писать.
    comeback_weeks = models.PositiveSmallIntegerField(default=4)

    class Meta(TenantModel.Meta):  # наследуем base_manager_name от TenantModel
        constraints = [
            models.CheckConstraint(
                condition=models.Q(slot_step_min__gte=5, slot_step_min__lte=120), name="booking_slot_step_range"
            ),
            models.CheckConstraint(condition=models.Q(min_lead_min__lte=7 * 24 * 60), name="booking_min_lead_range"),
            models.CheckConstraint(
                condition=models.Q(max_advance_days__gte=1, max_advance_days__lte=365), name="booking_advance_range"
            ),
            models.CheckConstraint(condition=models.Q(comeback_weeks__lte=12), name="booking_comeback_range"),
        ]


class OldSlug(BaseModel):
    """Прежний адрес барбера или шопа (D54): ссылки из Instagram и у клиентов продолжают работать.

    Указывает на сам кабинет или шоп, а не на новый адрес, поэтому цепочка смен не нужна.
    Чужой прежний адрес занять нельзя; свой — можно (запись тогда удаляется)."""

    slug = models.CharField(max_length=32)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, null=True, blank=True, related_name="old_slugs")
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, null=True, blank=True, related_name="old_slugs")

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("slug"), name="old_slug_unique_ci"),
            models.CheckConstraint(
                condition=models.Q(workspace__isnull=False, shop__isnull=True)
                | models.Q(workspace__isnull=True, shop__isnull=False),
                name="old_slug_one_target",
            ),
        ]


class LinkEventKind(models.TextChoices):
    OPENED = "opened", "Открыл ссылку"
    REGISTERED = "registered", "Поделился номером"
    BOOKED = "booked", "Записался сам"


class LinkEvent(BaseModel):
    """Статистика ссылки барбера или шопа (D55): один человек — одно событие каждого вида в день.

    visitor — обезличенный ключ (HMAC от Telegram id или от IP и браузера), не персональные данные."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, null=True, blank=True)
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, null=True, blank=True)
    kind = models.CharField(max_length=16, choices=LinkEventKind.choices)
    day = models.DateField()
    visitor = models.CharField(max_length=32)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "shop", "kind", "day", "visitor"],
                nulls_distinct=False,
                name="link_event_once_a_day",
            ),
            models.CheckConstraint(
                condition=models.Q(workspace__isnull=False, shop__isnull=True)
                | models.Q(workspace__isnull=True, shop__isnull=False),
                name="link_event_one_target",
            ),
        ]
        indexes = [models.Index(fields=["workspace", "day"]), models.Index(fields=["shop", "day"])]


def slug_taken(slug: str, *, workspace: Workspace | None = None, shop: Shop | None = None) -> bool:
    """Адрес занят сервисом, другим барбером или шопом — сейчас или раньше (D47, D54)."""
    if slug.lower() in RESERVED_SLUGS:
        return True
    workspaces = Workspace.objects.filter(slug__iexact=slug)
    shops = Shop.objects.filter(slug__iexact=slug)
    old = OldSlug.objects.filter(slug__iexact=slug)
    if workspace is not None:
        workspaces = workspaces.exclude(pk=workspace.pk)
        old = old.exclude(workspace=workspace)
    if shop is not None:
        shops = shops.exclude(pk=shop.pk)
        old = old.exclude(shop=shop)
    return workspaces.exists() or shops.exists() or old.exists()


def remember_old_slug(old: str, *, workspace: Workspace | None = None, shop: Shop | None = None) -> None:
    """Вызывать после смены адреса: старый адрес продолжит вести сюда (D54)."""
    owner = {"workspace": workspace} if workspace is not None else {"shop": shop}
    current = (workspace or shop).slug  # type: ignore[union-attr]
    if old.lower() == current.lower():
        return
    OldSlug.objects.filter(slug__iexact=current, **owner).delete()  # вернул себе прежний адрес
    OldSlug.objects.get_or_create(slug=old.lower(), defaults=owner)


def workspace_by_slug(slug: str, **filters: object) -> Workspace | None:
    """Барбер по текущему или прежнему адресу."""
    found = Workspace.objects.filter(slug__iexact=slug, **filters).first()
    if found is None:
        old = OldSlug.objects.filter(slug__iexact=slug, workspace__isnull=False).first()
        found = Workspace.objects.filter(old_slugs=old, **filters).first() if old else None
    return found


def shop_by_slug(slug: str) -> Shop | None:
    """Барбершоп по текущему или прежнему адресу."""
    found = Shop.objects.filter(slug__iexact=slug).first()
    if found is None:
        old = OldSlug.objects.filter(slug__iexact=slug, shop__isnull=False).select_related("shop").first()
        found = old.shop if old else None
    return found
