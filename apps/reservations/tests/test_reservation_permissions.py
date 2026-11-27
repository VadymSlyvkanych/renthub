import pytest
from django.contrib.auth.models import Group

pytestmark = pytest.mark.django_db


def _codenames(group_name: str) -> list[str]:
    return sorted(
        Group.objects.get(name=group_name)
        .permissions.filter(content_type__app_label="reservations")
        .values_list("codename", flat=True)
    )


def test_renter_can_add_and_change_reservations():
    assert _codenames("Renter") == ["add_reservation", "change_reservation"]


def test_lessor_can_only_change_reservations():
    assert _codenames("Lessor") == ["change_reservation"]
