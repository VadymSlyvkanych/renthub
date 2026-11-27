import pytest
from django.db import IntegrityError

from apps.users.errors import EmailAlreadyExistsError
from apps.users.services import UserService

pytestmark = pytest.mark.django_db

DATA = {"email": "anna@example.com", "password": "Sup3r-Secret-Pass", "first_name": "Anna"}


class _RaceRepository:
    """Email looks free on check, but the insert hits the unique constraint."""

    def exists_by_email(self, email: str) -> bool:
        return False

    def create(self, **fields):
        raise IntegrityError("UNIQUE constraint failed: users.email")


def test_register_returns_saved_user():
    user = UserService().register(DATA)

    assert user.pk is not None
    assert user.email == DATA["email"]
    assert user.check_password(DATA["password"])


def test_register_does_not_mutate_input():
    data = dict(DATA)

    UserService().register(data)

    assert data == DATA


def test_unique_constraint_race_becomes_domain_error():
    with pytest.raises(EmailAlreadyExistsError):
        UserService(repository=_RaceRepository()).register(DATA)
