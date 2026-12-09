from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import TelegramUser
from .roles import Roles


class TelegramLoginSerializer(serializers.Serializer):
    init_data = serializers.CharField(max_length=4096, trim_whitespace=False)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = TelegramUser
        fields = ["id", "telegram_id", "first_name", "last_name", "username", "language", "phone"]
        read_only_fields = fields


def roles_payload(roles: Roles) -> dict[str, Any]:
    workspace = roles.workspace
    return {
        "is_admin": roles.is_admin,
        "barber": (
            {"workspace_id": str(workspace.id), "slug": workspace.slug, "status": workspace.status}
            if workspace
            else None
        ),
    }
