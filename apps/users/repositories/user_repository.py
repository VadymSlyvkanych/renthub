from typing import Any

from django.contrib.auth.models import Group
from django.utils import timezone

from apps.users.constants import ROLE_TO_GROUP
from apps.users.models import User


class UserRepository:
    """Database access for users. Receives already validated data only."""

    def exists_by_email(self, email: str) -> bool:
        return User.objects.filter(email__iexact=email).exists()

    def free_username_for(self, email: str) -> str:
        return User.objects.generate_username(email)

    def exists_by_username(self, username: str) -> bool:
        return User.objects.filter(username__iexact=username).exists()

    def create(self, email: str, password: str, **fields: Any) -> User:
        return User.objects.create_user(email=email, password=password, **fields)

    def add_role(self, user: User, role: str) -> None:
        # Groups are created by migration 0002; get_or_create is a safety net
        # for a database where they were deleted by hand.
        group, _ = Group.objects.get_or_create(name=ROLE_TO_GROUP[role])
        user.groups.add(group)

    def update_last_login(self, user: User) -> None:
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
