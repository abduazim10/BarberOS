from __future__ import annotations

from rest_framework import authentication, exceptions
from rest_framework.request import Request

from .models import AuthSession, TelegramUser
from .roles import is_admin
from .services import find_active_session, revoke_session


class SessionTokenAuthentication(authentication.BaseAuthentication):
    """`Authorization: Bearer <token>` — токен, выданный после проверки initData."""

    keyword = "Bearer"

    def authenticate(self, request: Request) -> tuple[TelegramUser, AuthSession] | None:
        header = authentication.get_authorization_header(request).decode("latin-1")
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise exceptions.AuthenticationFailed("Неверный формат заголовка Authorization")

        session = find_active_session(parts[1])
        if session is None:
            raise exceptions.AuthenticationFailed("Сессия недействительна или истекла")

        # Если админа убрали из списка, его админ-сессии перестают работать сразу.
        if session.is_admin and not is_admin(session.user):
            revoke_session(session)
            raise exceptions.AuthenticationFailed("Сессия недействительна или истекла")

        return session.user, session

    def authenticate_header(self, request: Request) -> str:
        return self.keyword


def request_user(request: Request) -> TelegramUser:
    """Типизированный доступ к пользователю запроса (после аутентификации)."""
    user = request.user
    if not isinstance(user, TelegramUser):
        raise exceptions.NotAuthenticated()
    return user


def request_session(request: Request) -> AuthSession:
    session = request.auth
    if not isinstance(session, AuthSession):
        raise exceptions.NotAuthenticated()
    return session
