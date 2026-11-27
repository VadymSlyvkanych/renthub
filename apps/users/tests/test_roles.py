import pytest
from django.contrib.auth.models import Group

from apps.users.choices import RoleChoices
from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_role_groups_are_created_by_migration():
    assert set(Group.objects.values_list("name", flat=True)) >= {"Renter", "Lessor"}


def test_user_without_groups_has_no_roles(user_factory):
    user = user_factory()

    assert user.roles == []
    assert not user.has_role(RoleChoices.RENTER)
    assert not user.has_role(RoleChoices.LESSOR)


def test_user_can_have_both_roles(user_factory):
    user = user_factory(roles=[RoleChoices.RENTER, RoleChoices.LESSOR])

    assert user.roles == ["LESSOR", "RENTER"]
    assert user.has_role(RoleChoices.RENTER)
    assert user.has_role(RoleChoices.LESSOR)


def test_roles_ignore_unrelated_groups(renter):
    renter.groups.add(Group.objects.create(name="Moderators"))

    assert renter.roles == ["RENTER"]


def test_roles_use_prefetched_groups(renter, django_assert_num_queries):
    user = User.objects.prefetch_related("groups").get(pk=renter.pk)

    with django_assert_num_queries(0):
        assert user.roles == ["RENTER"]
        assert user.has_role(RoleChoices.RENTER)


def test_me_shows_both_roles(user_factory, auth_client_factory):
    user = user_factory(roles=[RoleChoices.RENTER, RoleChoices.LESSOR])

    response = auth_client_factory(user).get("/api/v1/auth/me/")

    assert response.data["roles"] == ["LESSOR", "RENTER"]
