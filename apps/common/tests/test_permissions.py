from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.common.permissions import IsLessor, IsOwner, IsRenter
from apps.users.choices import RoleChoices


def _request(user):
    return SimpleNamespace(user=user)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("permission", "roles", "allowed"),
    [
        (IsLessor, [RoleChoices.LESSOR], True),
        (IsLessor, [RoleChoices.RENTER], False),
        (IsLessor, [], False),
        (IsLessor, [RoleChoices.RENTER, RoleChoices.LESSOR], True),
        (IsRenter, [RoleChoices.RENTER], True),
        (IsRenter, [RoleChoices.LESSOR], False),
        (IsRenter, [], False),
        (IsRenter, [RoleChoices.RENTER, RoleChoices.LESSOR], True),
    ],
)
def test_role_permissions(user_factory, permission, roles, allowed):
    user = user_factory(roles=roles)

    assert permission().has_permission(_request(user), view=None) is allowed


@pytest.mark.parametrize("permission", [IsLessor, IsRenter])
def test_role_permissions_deny_anonymous(permission):
    assert permission().has_permission(_request(AnonymousUser()), view=None) is False


def test_role_permissions_expose_error_codes():
    assert IsLessor.code == "NOT_LESSOR"
    assert IsRenter.code == "NOT_RENTER"


def _user(pk: int):
    return SimpleNamespace(id=pk, is_authenticated=True)


def test_is_owner_uses_default_owner_field():
    obj = SimpleNamespace(owner_id=1)
    view = SimpleNamespace()

    assert IsOwner().has_object_permission(_request(_user(1)), view, obj)
    assert not IsOwner().has_object_permission(_request(_user(2)), view, obj)


def test_is_owner_uses_owner_field_from_view():
    obj = SimpleNamespace(user_id=7)
    view = SimpleNamespace(owner_field="user")

    assert IsOwner().has_object_permission(_request(_user(7)), view, obj)


def test_is_owner_denies_anonymous():
    obj = SimpleNamespace(owner_id=None)

    assert not IsOwner().has_object_permission(_request(AnonymousUser()), SimpleNamespace(), obj)
