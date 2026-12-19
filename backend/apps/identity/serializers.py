from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Language, TelegramUser
from .roles import Roles


class TelegramLoginSerializer(serializers.Serializer):
    init_data = serializers.CharField(max_length=4096, trim_whitespace=False)


class LanguageSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=Language.choices)


class UserSerializer(serializers.ModelSerializer):
    # Mini App по этому флагу сразу показывает экран «поделитесь номером в боте».
    has_verified_phone = serializers.BooleanField(read_only=True)

    class Meta:
        model = TelegramUser
        fields = ["id", "telegram_id", "first_name", "last_name", "username", "language", "phone", "has_verified_phone"]
        read_only_fields = fields


def roles_payload(roles: Roles) -> dict[str, Any]:
    workspace = roles.workspace
    return {
        "is_admin": roles.is_admin,
        "barber": (
            {
                "workspace_id": str(workspace.id),
                "slug": workspace.slug,
                "status": workspace.status,
                # Барбершоп (3.16): владелец видит раздел шопа, барбер — только своё.
                "shop": (
                    {
                        "id": str(workspace.shop.id),
                        "name": workspace.shop.display_name,
                        "is_owner": workspace.is_shop_owner,
                    }
                    if workspace.shop
                    else None
                ),
            }
            if workspace
            else None
        ),
    }
