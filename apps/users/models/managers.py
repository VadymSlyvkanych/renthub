import re
from itertools import count
from typing import Any

from django.contrib.auth.base_user import BaseUserManager

from apps.users.constants.usernames import GENERATED_USERNAME_PREFIX

# What Django's username validator allows, minus "@" (it would look like an email).
_NOT_ALLOWED = re.compile(r"[^\w.+-]")


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """Single source of truth for email format: trimmed and fully lowercased.

        Django's default only lowercases the domain part; we lowercase the whole
        address so that "Anna@Example.com" and "anna@example.com" are one user.
        """
        return (email or "").strip().lower()

    def generate_username(self, email: str) -> str:
        """A free username from the email's local part, for users who did not
        choose one: "anna@mail.de" -> "anna", then "anna2", "anna3"... if taken
        (ignoring case, like the unique constraint)."""
        base = _NOT_ALLOWED.sub("", self.normalize_email(email).split("@")[0])
        base = base or GENERATED_USERNAME_PREFIX
        max_length = self.model._meta.get_field("username").max_length
        for number in count(1):
            suffix = "" if number == 1 else str(number)
            candidate = base[: max_length - len(suffix)] + suffix
            if not self.filter(username__iexact=candidate).exists():
                return candidate
        raise AssertionError("unreachable")

    def get_by_natural_key(self, username: str | None):
        # Used by authenticate(): makes login by email case-insensitive.
        return self.get(**{self.model.USERNAME_FIELD: self.normalize_email(username)})

    def _create_user(self, email: str, password: str | None, **extra_fields: Any):
        email = self.normalize_email(email)
        if not email:
            raise ValueError("Email is required")
        username = (extra_fields.pop("username", None) or "").strip()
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
