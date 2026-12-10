"""The admin site saves models directly, so it must not become a way around
ReservationService: no adding, no editing dates, status only via the service."""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from apps.reservations.choices import ReservationStatus as S
from apps.reservations.errors import CantBeCanceledError

pytestmark = pytest.mark.django_db

CHANGELIST_URL = reverse("admin:reservations_reservation_changelist")


@pytest.fixture
def admin_client_(client, user_factory):
    client.force_login(user_factory(is_staff=True, is_superuser=True))
    return client


def _run_action(client, action: str, *reservations):
    return client.post(
        CHANGELIST_URL,
        {"action": action, "_selected_action": [r.pk for r in reservations]},
        follow=True,
    )


def test_reservations_cannot_be_added_in_admin(admin_client_):
    response = admin_client_.get(reverse("admin:reservations_reservation_add"))

    assert response.status_code == 403


def test_dates_listing_user_and_status_are_read_only(admin_client_, reservation_factory):
    reservation = reservation_factory()
    url = reverse("admin:reservations_reservation_change", args=[reservation.pk])
    form_fields = admin_client_.get(url).context["adminform"].form.fields

    for field in ("listing", "user", "start_date", "end_date", "status", "total_price"):
        assert field not in form_fields


def test_changelist_renders(admin_client_, reservation_factory):
    reservation_factory()

    assert admin_client_.get(CHANGELIST_URL).status_code == 200


def test_confirm_action_goes_through_the_service(admin_client_, reservation_factory):
    reservation = reservation_factory(status=S.PENDING)

    _run_action(admin_client_, "confirm", reservation)

    reservation.refresh_from_db()
    assert reservation.status == S.CONFIRMED


def test_cancel_action_applies_renter_rules(admin_client_, reservation_factory):
    allowed = reservation_factory(start=10)
    # a confirmed booking can't be canceled by the renter later than 2 days before
    too_late = reservation_factory(start=1, status=S.CONFIRMED)

    response = _run_action(admin_client_, "cancel_as_renter", allowed, too_late)

    allowed.refresh_from_db()
    too_late.refresh_from_db()
    assert allowed.status == S.CANCELED
    assert too_late.status == S.CONFIRMED
    errors = [str(m) for m in get_messages(response.wsgi_request) if m.level_tag == "error"]
    assert errors == [f"#{too_late.pk}: {CantBeCanceledError.default_detail}"]


def test_action_respects_the_state_machine(admin_client_, reservation_factory):
    canceled = reservation_factory(status=S.CANCELED)

    _run_action(admin_client_, "confirm", canceled)

    canceled.refresh_from_db()
    assert canceled.status == S.CANCELED


def test_check_in_not_before_check_in_day(admin_client_, reservation_factory):
    future = reservation_factory(start=5, status=S.CONFIRMED)
    today = reservation_factory(start=0, status=S.CONFIRMED)

    _run_action(admin_client_, "check_in", future, today)

    future.refresh_from_db()
    today.refresh_from_db()
    assert future.status == S.CONFIRMED
    assert today.status == S.CHECKED_IN


def test_cancel_as_owner_records_the_lessor(admin_client_, reservation_factory):
    reservation = reservation_factory(start=1, status=S.CONFIRMED)

    _run_action(admin_client_, "cancel_as_owner", reservation)

    reservation.refresh_from_db()
    assert (reservation.status, reservation.canceled_by) == (S.CANCELED, "LESSOR")
