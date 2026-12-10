from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from apps.users.models import User
from apps.users.serializers.user_serializer import UserSerializer


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField(
        required=False, max_length=254, help_text="Email or username (case-insensitive)."
    )
    # Older clients send "email"; it is accepted as the login too.
    email = serializers.CharField(required=False, max_length=254, help_text="Same as login.")
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        login = (attrs.get("login") or attrs.get("email") or "").strip()
        if not login:
            raise serializers.ValidationError({"login": ["This field is required."]})
        return {"login": login, "password": attrs["password"]}


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()


class RefreshSerializer(TokenRefreshSerializer):
    """SimpleJWT's refresh, but a token of a deleted user is just an invalid
    token (401), not a server error: SimpleJWT looks the user up with .get()
    and lets User.DoesNotExist through (e.g. after the demo data is re-seeded,
    a browser still holds a token of the old demo user)."""

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        try:
            return super().validate(attrs)
        except User.DoesNotExist as exc:
            raise InvalidToken("The user of this token no longer exists.") from exc
