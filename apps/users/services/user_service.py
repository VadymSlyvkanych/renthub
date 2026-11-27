from typing import Any

from django.db import IntegrityError, transaction

from apps.users.errors import EmailAlreadyExistsError
from apps.users.models import User
from apps.users.repositories import UserRepository


class UserService:
    def __init__(self, repository: UserRepository | None = None) -> None:
        self.repository = repository or UserRepository()

    def register(self, data: dict[str, Any]) -> User:
        """Create a new user. `data` must come from RegisterSerializer."""
        fields = dict(data)
        email = fields.pop("email")
        password = fields.pop("password")

        if self.repository.exists_by_email(email):
            raise EmailAlreadyExistsError()

        try:
            # Savepoint: a concurrent registration with the same email hits the
            # unique constraint; turn it into the same domain error.
            with transaction.atomic():
                return self.repository.create(email=email, password=password, **fields)
        except IntegrityError as exc:
            raise EmailAlreadyExistsError() from exc
