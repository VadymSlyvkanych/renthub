import re
from itertools import count
from typing import Any

from django.contrib.auth.base_user import BaseUserManager

from apps.users.constants.usernames import (
    GENERATED_USERNAME_PREFIX,
    USERNAME_MAX_LENGTH,
    USERNAME_MIN_LENGTH,
)

_NOT_ALLOWED = re.compile(r"[^a-z0-9_.-]")


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """Single source of truth for email format: trimmed and fully lowercased.

        Django's default only lowercases the domain part; we lowercase the whole
        address so that "Anna@Example.com" and "anna@example.com" are one user.
        """
        return (email or "").strip().lower()

    @classmethod
    def normalize_username(cls, username: str | None) -> str:
        """Usernames are stored trimmed and lowercase ("Anna" == "anna")."""
        return (username or "").strip().lower()

    def generate_username(self, email: str) -> str:
        """A free username from the email's local part, for users who did not
        choose one: "Anna.Schmidt+x@mail.de" -> "anna.schmidtx", then
        "anna.schmidtx2", "anna.schmidtx3"... if taken."""
        base = _NOT_ALLOWED.sub("", self.normalize_email(email).split("@")[0])
        if not base[:1].isalpha():
            base = GENERATED_USERNAME_PREFIX + base
        base = base.ljust(USERNAME_MIN_LENGTH, "0")
        for number in count(1):
            suffix = "" if number == 1 else str(number)
            candidate = base[: USERNAME_MAX_LENGTH - len(suffix)] + suffix
            if not self.filter(username=candidate).exists():
                return candidate
        raise AssertionError("unreachable")

    def get_by_natural_key(self, username: str | None):
        # Used by authenticate(): makes login by email case-insensitive.
        return self.get(**{self.model.USERNAME_FIELD: self.normalize_email(username)})

    def _create_user(self, email: str, password: str | None, **extra_fields: Any):
        email = self.normalize_email(email)
        if not email:
            raise ValueError("Email is required")
        username = self.normalize_username(extra_fields.pop("username", None))
        user = self.model(
            email=email, username=username or self.generate_username(email), **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields: Any):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True")
        return self._create_user(email, password, **extra_fields)
