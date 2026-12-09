from __future__ import annotations

from rest_framework import serializers

from .models import Client


class ClientSerializer(serializers.ModelSerializer):
    has_telegram = serializers.SerializerMethodField()
    has_active_link = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            "id",
            "name",
            "phone",
            "phone_source",
            "notes",
            "is_blocked",
            "created_by",
            "has_telegram",
            "has_active_link",
            "linked_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "phone",
            "phone_source",
            "is_blocked",
            "created_by",
            "has_telegram",
            "has_active_link",
            "linked_at",
            "created_at",
        ]

    def get_has_telegram(self, client: Client) -> bool:
        return client.telegram_user_id is not None

    def get_has_active_link(self, client: Client) -> bool:
        return bool(client.link_token_hash)

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Укажите имя клиента")
        return value.strip()


class ManualClientSerializer(serializers.Serializer):
    """Клиент без Telegram, которого барбер заводит сам: имя обязательно, телефон — по желанию."""

    name = serializers.CharField(max_length=128)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Укажите имя клиента")
        return value
