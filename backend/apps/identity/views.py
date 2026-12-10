from __future__ import annotations

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.exceptions import DomainError

from .authentication import request_session, request_user
from .init_data import InitDataError
from .roles import resolve_roles
from .serializers import LanguageSerializer, TelegramLoginSerializer, UserSerializer, roles_payload
from .services import login_with_init_data, revoke_session


def _client_ip(request: Request) -> str | None:
    # За Nginx адрес клиента приходит в X-Real-IP (Nginx перезаписывает заголовок).
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


class TelegramLoginView(APIView):
    """Обмен подписанного initData Mini App на токен сессии."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        serializer = TelegramLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            issued = login_with_init_data(
                serializer.validated_data["init_data"],
                ip=_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except InitDataError as exc:
            if exc.reason == "bot_token_not_configured":
                raise DomainError("auth_unavailable", "Вход временно недоступен", http_status=503) from exc
            # Причину не раскрываем клиенту — она в логах.
            raise DomainError("invalid_init_data", "Не удалось подтвердить вход через Telegram", 401) from exc

        user = issued.session.user
        return Response(
            {
                "token": issued.token,
                "expires_at": issued.session.expires_at,
                "user": UserSerializer(user).data,
                "roles": roles_payload(resolve_roles(user)),
            },
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user = request_user(request)
        return Response({"user": UserSerializer(user).data, "roles": roles_payload(resolve_roles(user))})

    def patch(self, request: Request) -> Response:
        """Сменить язык (переключатель RU / UZ в Mini App, раздел 3.12)."""
        serializer = LanguageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request_user(request)
        user.language = serializer.validated_data["language"]
        user.language_chosen_at = timezone.now()
        user.save(update_fields=["language", "language_chosen_at", "updated_at"])
        return Response({"user": UserSerializer(user).data, "roles": roles_payload(resolve_roles(user))})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        revoke_session(request_session(request))
        return Response(status=status.HTTP_204_NO_CONTENT)
