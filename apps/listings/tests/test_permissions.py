from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser, Group

from apps.common.permissions import HasPermission
from apps.users.choices import RoleChoices

pytestmark = pytest.mark.django_db

LISTING_PERMS = ["listings.add_listing", "listings.change_listing", "listings.delete_listing"]


def test_lessor_group_has_exactly_listing_write_permissions():
    codenames = (
        Group.objects.get(name="Lessor")
        .permissions.filter(content_type__app_label="listings")
        .values_list("codename", flat=True)
    )

    assert sorted(codenames) == ["add_listing", "change_listing", "delete_listing"]


def test_renter_group_has_no_listing_permissions():
    assert (
        not Group.objects.get(name="Renter")
        .permissions.filter(content_type__app_label="listings")
        .exists()
    )


@pytest.mark.parametrize("perm", LISTING_PERMS)
def test_lessor_has_listing_permissions(lessor, perm):
    assert lessor.has_perm(perm)


@pytest.mark.parametrize("perm", LISTING_PERMS)
def test_renter_has_no_listing_permissions(renter, perm):
    assert not renter.has_perm(perm)


def test_user_with_both_roles_gets_lessor_permissions(user_factory):
    user = user_factory(roles=[RoleChoices.RENTER, RoleChoices.LESSOR])

    assert user.has_perm("listings.add_listing")


def test_has_permission_class(lessor, renter):
    permission = HasPermission("listings.add_listing")()

    assert permission.has_permission(SimpleNamespace(user=lessor), view=None)
    assert not permission.has_permission(SimpleNamespace(user=renter), view=None)
    assert not permission.has_permission(SimpleNamespace(user=AnonymousUser()), view=None)


def test_permissions_are_checked_with_one_query(lessor, django_assert_num_queries):
    with django_assert_num_queries(2):  # user perms + group perms, then cached
        for perm in LISTING_PERMS:
            assert lessor.has_perm(perm)
