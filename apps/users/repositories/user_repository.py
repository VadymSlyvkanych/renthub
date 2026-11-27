from typing import Any

from django.utils import timezone

from apps.users.models import User


class UserRepository:
    """Database access for users. Receives already validated data only."""

    def exists_by_email(self, email: str) -> bool:
        return User.objects.filter(email__iexact=email).exists()

    def create(self, email: str, password: str, **fields: Any) -> User:
        return User.objects.create_user(email=email, password=password, **fields)

    def update_last_login(self, user: User) -> None:
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
