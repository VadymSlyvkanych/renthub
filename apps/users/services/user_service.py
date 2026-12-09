from typing import Any

from django.db import IntegrityError, transaction

from apps.users.constants.roles import DEFAULT_ROLES
from apps.users.errors import EmailAlreadyExistsError, UsernameAlreadyExistsError
from apps.users.models import User
from apps.users.repositories import UserRepository


class UserService:
    def __init__(self, repository: UserRepository | None = None) -> None:
        self.repository = repository or UserRepository()

    def suggest_username(self, email: str) -> str:
        """A free username for the registration form (first part of the email,
        a number added if taken). Not reserved: register() checks again."""
        return self.repository.free_username_for(email)

    def register(self, data: dict[str, Any]) -> User:
        """Create a new user with both roles (DEFAULT_ROLES); an administrator
        can take one away later. Without a username one is generated from the
        email (UserManager). `data` must come from RegisterSerializer."""
        fields = dict(data)
        email = fields.pop("email")
        password = fields.pop("password")
        username = fields.get("username")

        if self.repository.exists_by_email(email):
            raise EmailAlreadyExistsError()
        if username and self.repository.exists_by_username(username):
            raise UsernameAlreadyExistsError()

        try:
            # User and role groups are saved together or not at all. The savepoint
            # also turns a concurrent duplicate into the same domain error.
            with transaction.atomic():
                user = self.repository.create(email=email, password=password, **fields)
                for role in DEFAULT_ROLES:
                    self.repository.add_role(user, role)
        except IntegrityError as exc:
            if username and self.repository.exists_by_username(username):
                raise UsernameAlreadyExistsError() from exc
            raise EmailAlreadyExistsError() from exc
        return user
