from dataclasses import dataclass

from django.contrib.auth import authenticate
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.errors import InvalidCredentialsError, InvalidRefreshTokenError
from apps.users.models import User
from apps.users.repositories import UserRepository


@dataclass(frozen=True)
class AuthResult:
    access: str
    refresh: str
    user: User


class AuthService:
    def __init__(self, repository: UserRepository | None = None) -> None:
        self.repository = repository or UserRepository()

    def login(self, login: str, password: str) -> AuthResult:
        """login is the email or the username (EmailOrUsernameBackend: both
        case-insensitive; None for inactive users)."""
        user = authenticate(username=login, password=password)
        if user is None:
            raise InvalidCredentialsError()

        self.repository.update_last_login(user)
        refresh = RefreshToken.for_user(user)
        return AuthResult(access=str(refresh.access_token), refresh=str(refresh), user=user)

    def logout(self, user: User, refresh_token: str) -> None:
        """Revoke the refresh token. The access token stays valid until it expires."""
        try:
            token = RefreshToken(refresh_token)  # also rejects already blacklisted tokens
        except TokenError as exc:
            raise InvalidRefreshTokenError() from exc

        # A user may only revoke their own tokens.
        if str(token.get("user_id")) != str(user.pk):
            raise InvalidRefreshTokenError()

        token.blacklist()
