from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.users.constants.usernames import EMAIL_MARK
from apps.users.models import User

USERNAME_MAX_LENGTH = User._meta.get_field("username").max_length


class RegisterSerializer(serializers.Serializer):
    """Input DTO for registration. Only these fields can be set by the client."""

    # Optional: the username is the public name; a real name may be added.
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(max_length=254)
    # Optional: generated from the email if not given. Django's own rules
    # (letters, digits, . + - _ and @), but no "@" here: see EMAIL_MARK.
    username = serializers.CharField(
        required=False,
        max_length=USERNAME_MAX_LENGTH,
        validators=[UnicodeUsernameValidator()],
    )
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    # No role here: every new user gets both roles (UserService.register).

    def validate_first_name(self, value: str) -> str:
        return value.strip()

    def to_internal_value(self, data):
        # An empty username means "not given" (generated from the email).
        if isinstance(data, dict) and isinstance(data.get("username"), str):
            username = data["username"].strip()
            data = {key: value for key, value in data.items() if key != "username"}
            if username:
                data["username"] = username
        return super().to_internal_value(data)

    def validate_username(self, value: str) -> str:
        if EMAIL_MARK in value:
            raise serializers.ValidationError('A username can\'t contain "@".')
        return value

    def validate_email(self, value: str) -> str:
        # Normalize early so the duplicate check and the response use the final form.
        return User.objects.normalize_email(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Run Django password validators against an unsaved user so that
        # "password too similar to email/name" is also checked.
        candidate = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs
