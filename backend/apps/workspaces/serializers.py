from __future__ import annotations

import re
import zoneinfo
from typing import Any

from django.conf import settings
from rest_framework import serializers

from .models import RESERVED_SLUGS, SALON_THEMES, BookingSettings, Shop, Workspace, WorkspacePhoto, slug_taken

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_]{2,31}$")
CARD_PATTERN = re.compile(r"^\d{16}$")


def clean_slug(value: str, *, workspace: Workspace | None = None, shop: Shop | None = None) -> str:
    """Адрес ссылки барбера или шопа: формат, служебные слова, не занят другим (свой — можно)."""
    slug = value.lower()
    if not SLUG_PATTERN.match(slug):
        raise serializers.ValidationError("Только латиница, цифры и _, от 3 до 32 символов, не с _")
    if slug in RESERVED_SLUGS:
        raise serializers.ValidationError("Этот адрес занят сервисом, выберите другой")
    if slug_taken(slug, workspace=workspace, shop=shop):
        raise serializers.ValidationError("Этот адрес уже занят")
    return slug


def luhn_valid(digits: str) -> bool:
    """Контрольная цифра банковской карты: сумма по алгоритму Луна делится на 10."""
    total = 0
    for position, char in enumerate(reversed(digits)):
        digit = int(char)
        if position % 2 == 1:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


class ProfileSerializer(serializers.ModelSerializer):
    """Профиль барбера и его места работы."""

    client_link = serializers.SerializerMethodField()
    # Объявлено явно, чтобы приводить адрес к нижнему регистру ДО проверки формата
    # (иначе валидатор модели отклонил бы «Aziz_Cuts» раньше validate_slug).
    slug = serializers.CharField(max_length=32, required=False)
    # Карта для предоплаты (тариф 2). Пустая строка — карта удалена, предоплата отключится.
    card_number = serializers.CharField(max_length=32, required=False, allow_blank=True)
    plan = serializers.SerializerMethodField()
    is_shop_owner = serializers.BooleanField(read_only=True)
    is_salon = serializers.BooleanField(read_only=True)

    class Meta:
        model = Workspace
        fields = [
            "slug",
            "display_name",
            "description",
            "place_description",
            "arrival_note",  # «Что ждёт на месте» — в напоминании за 2 часа (D38)
            "address",
            "latitude",
            "longitude",
            "timezone",
            "status",
            "active_until",
            "client_link",
            "plan",
            "card_number",
            "card_holder",
            "payment_window_min",
            "theme",  # интерфейс Mini App (D62); пусто — ещё не выбран
            "is_shop_owner",  # раздел «Барбершоп» в кабинете (3.16)
            "is_salon",  # сфера по тарифу: какие интерфейсы предлагать (D71)
        ]
        read_only_fields = ["status", "active_until", "client_link", "plan", "payment_window_min"]

    def get_plan(self, workspace: Workspace) -> dict[str, Any] | None:
        plan = workspace.plan
        return {"code": plan.code, "has_prepayment": plan.has_prepayment} if plan else None

    def validate_card_number(self, value: str) -> str:
        """16 цифр и верная контрольная цифра (алгоритм Луна, D23) — ловит опечатки."""
        digits = re.sub(r"[\s-]", "", value)
        if not digits:
            return ""
        if not CARD_PATTERN.match(digits) or not luhn_valid(digits):
            raise serializers.ValidationError("Проверьте номер карты: 16 цифр без ошибок")
        return digits

    def validate_card_holder(self, value: str) -> str:
        return " ".join(value.split())

    def validate_theme(self, value: str) -> str:
        if not value:
            raise serializers.ValidationError("Выберите интерфейс")
        if isinstance(self.instance, Workspace) and (value in SALON_THEMES) != self.instance.is_salon:
            raise serializers.ValidationError("Этот интерфейс не входит в ваш тариф")
        return value

    def to_representation(self, workspace: Workspace) -> dict[str, Any]:
        return {**super().to_representation(workspace), "theme": workspace.chosen_theme}

    def get_client_link(self, workspace: Workspace) -> str | None:
        if not settings.TELEGRAM_BOT_USERNAME:
            return None
        return f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start=b_{workspace.slug}"

    def validate_slug(self, value: str) -> str:
        return clean_slug(value, workspace=self.instance if isinstance(self.instance, Workspace) else None)

    def validate_display_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Укажите имя")
        return value.strip()

    def validate_timezone(self, value: str) -> str:
        if value not in zoneinfo.available_timezones():
            raise serializers.ValidationError("Неизвестный часовой пояс")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        latitude = attrs.get("latitude", getattr(self.instance, "latitude", None))
        longitude = attrs.get("longitude", getattr(self.instance, "longitude", None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({"latitude": "Укажите обе координаты точки на карте"})
        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({"latitude": "Широта от -90 до 90"})
        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({"longitude": "Долгота от -180 до 180"})
        return attrs


class MapLinkSerializer(serializers.Serializer):
    link = serializers.CharField(max_length=2000)


class PhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = WorkspacePhoto
        fields = ["id", "url", "sort_order"]
        read_only_fields = fields

    def get_url(self, photo: WorkspacePhoto) -> str:
        return photo.image.url


class PhotoUploadSerializer(serializers.Serializer):
    image = serializers.FileField()


class BookingSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingSettings
        fields = ["slot_step_min", "min_lead_min", "max_advance_days", "comeback_weeks"]

    def validate_comeback_weeks(self, value: int) -> int:
        if value > 12:
            raise serializers.ValidationError("От 0 до 12 недель")
        return value

    def validate_slot_step_min(self, value: int) -> int:
        if not 5 <= value <= 120 or value % 5:
            raise serializers.ValidationError("Шаг — от 5 до 120 минут, кратно 5")
        return value

    def validate_min_lead_min(self, value: int) -> int:
        if value > 7 * 24 * 60:
            raise serializers.ValidationError("Не больше 7 дней")
        return value

    def validate_max_advance_days(self, value: int) -> int:
        if not 1 <= value <= 365:
            raise serializers.ValidationError("От 1 до 365 дней")
        return value
