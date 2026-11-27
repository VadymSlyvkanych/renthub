"""Shared pytest fixtures for all apps."""

from collections.abc import Callable, Iterable
from itertools import count

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.choices import RoleChoices
from apps.users.models import User
from apps.users.repositories import UserRepository

DEFAULT_PASSWORD = "Sup3r-Secret-Pass"
_user_numbers = count(1)


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user_factory(db) -> Callable[..., User]:
    def create(*, roles: Iterable[str] = (), **fields) -> User:
        number = next(_user_numbers)
        fields.setdefault("email", f"user{number}@example.com")
        fields.setdefault("first_name", f"User{number}")
        fields.setdefault("password", DEFAULT_PASSWORD)
        repository = UserRepository()
        user = repository.create(**fields)
        for role in roles:
            repository.add_role(user, role)
        return user

    return create


@pytest.fixture
def renter(user_factory) -> User:
    return user_factory(roles=[RoleChoices.RENTER])


@pytest.fixture
def lessor(user_factory) -> User:
    return user_factory(roles=[RoleChoices.LESSOR])


@pytest.fixture
def auth_client_factory() -> Callable[[User], APIClient]:
    """APIClient authenticated with a fresh JWT access token for the given user."""

    def create(user: User) -> APIClient:
        client = APIClient()
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    return create
