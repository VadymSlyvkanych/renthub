from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.users.constants.usernames import (
    USERNAME_HELP,
    USERNAME_MAX_LENGTH,
    USERNAME_MIN_LENGTH,
    USERNAME_REGEX,
)
from apps.users.models import User


class RegisterSerializer(serializers.Serializer):
    """Input DTO for registration. Only these fields can be set by the client."""

    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(max_length=254)
    # Optional: generated from the email if not given.
    username = serializers.RegexField(
        USERNAME_REGEX,
        required=False,
        min_length=USERNAME_MIN_LENGTH,
        max_length=USERNAME_MAX_LENGTH,
        help_text=USERNAME_HELP,
        error_messages={"invalid": USERNAME_HELP},
    )
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    # No role here: every new user gets both roles (UserService.register).

    def validate_first_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("This field may not be blank.")
        return value

    def to_internal_value(self, data):
        # Normalize before the format check: "AnnaS" is accepted as "annas";
        # an empty one means "not given" (generated from the email).
        if isinstance(data, dict) and isinstance(data.get("username"), str):
            username = User.objects.normalize_username(data["username"])
            data = {key: value for key, value in data.items() if key != "username"}
            if username:
                data["username"] = username
        return super().to_internal_value(data)

    def validate_email(self, value: str) -> str:
        # Normalize early so the duplicate check and the response use the final form.
        return User.objects.normalize_email(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Run Django password validators against an unsaved user so that
        # "password too similar to email/name" is also checked.
        candidate = User(
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs.get("last_name", ""),
        )
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs
