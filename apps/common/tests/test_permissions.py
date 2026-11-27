from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.common.permissions import IsLessor, IsOwner, IsRenter
from apps.users.choices import RoleChoices
from apps.users.models import User


def _request(user):
    return SimpleNamespace(user=user)


def _user(role: str, pk: int = 1) -> User:
    return User(id=pk, email=f"user{pk}@example.com", role=role)


@pytest.mark.parametrize(
    ("permission", "role", "allowed"),
    [
        (IsLessor, RoleChoices.LESSOR, True),
        (IsLessor, RoleChoices.RENTER, False),
        (IsRenter, RoleChoices.RENTER, True),
        (IsRenter, RoleChoices.LESSOR, False),
    ],
)
def test_role_permissions(permission, role, allowed):
    assert permission().has_permission(_request(_user(role)), view=None) is allowed


@pytest.mark.parametrize("permission", [IsLessor, IsRenter])
def test_role_permissions_deny_anonymous(permission):
    assert permission().has_permission(_request(AnonymousUser()), view=None) is False


def test_role_permissions_expose_error_codes():
    assert IsLessor.code == "NOT_LESSOR"
    assert IsRenter.code == "NOT_RENTER"


def test_is_owner_uses_default_owner_field():
    obj = SimpleNamespace(owner_id=1)
    view = SimpleNamespace()

    assert IsOwner().has_object_permission(_request(_user(RoleChoices.LESSOR, pk=1)), view, obj)
    assert not IsOwner().has_object_permission(_request(_user(RoleChoices.LESSOR, pk=2)), view, obj)


def test_is_owner_uses_owner_field_from_view():
    obj = SimpleNamespace(user_id=7)
    view = SimpleNamespace(owner_field="user")

    assert IsOwner().has_object_permission(_request(_user(RoleChoices.RENTER, pk=7)), view, obj)


def test_is_owner_denies_anonymous():
    obj = SimpleNamespace(owner_id=None)

    assert not IsOwner().has_object_permission(_request(AnonymousUser()), SimpleNamespace(), obj)
