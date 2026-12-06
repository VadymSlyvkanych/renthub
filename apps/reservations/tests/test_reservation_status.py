import itertools

import pytest
from django.urls import reverse
from rest_framework import status as http

from apps.reservations.choices import ReservationStatus as S
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

# The specification: every allowed (role, from, to). Everything else must fail.
ALLOWED = {
    ("renter", S.PENDING, S.CANCELED),
    ("renter", S.CONFIRMED, S.CANCELED),
    ("lessor", S.PENDING, S.CONFIRMED),
    ("lessor", S.PENDING, S.REJECTED),
    ("lessor", S.CONFIRMED, S.CHECKED_IN),
    ("lessor", S.CONFIRMED, S.CANCELED),
}
ROLE_TARGETS = {
    "renter": {S.CANCELED},
    "lessor": {S.CONFIRMED, S.REJECTED, S.CHECKED_IN, S.CANCELED},
}

ALL_CASES = list(itertools.product(["renter", "lessor"], list(S), list(S)))


def status_url(pk: int) -> str:
    return reverse("reservations:status", args=[pk])


@pytest.fixture
def make_reservation(reservation_factory, auth_client_factory):
    """Reservation in the given status + API clients for its renter and listing owner."""

    def make(current_status, start=10):
        reservation = reservation_factory(status=current_status, start=start)
        clients = {
            "renter": auth_client_factory(reservation.user),
            "lessor": auth_client_factory(reservation.listing.owner),
        }
        return reservation, clients

    return make


@pytest.mark.parametrize(("role", "current", "target"), ALL_CASES)
def test_transition_table(make_reservation, role, current, target):
    # Check-in is only possible from the check-in day: use a stay starting today
    # for CHECKED_IN, otherwise one far enough ahead to pass the cancel deadline.
    start = 0 if target == S.CHECKED_IN else 10
    reservation, clients = make_reservation(current, start=start)

    response = clients[role].patch(status_url(reservation.id), {"status": target})

    reservation.refresh_from_db()
    if (role, current, target) in ALLOWED:
        assert response.status_code == http.HTTP_200_OK, response.data
        assert response.data["status"] == target
        assert reservation.status == target
    elif target not in ROLE_TARGETS[role]:
        assert response.status_code == http.HTTP_403_FORBIDDEN, response.data
        assert response.data["error"] == "STATUS_NOT_ALLOWED_FOR_ROLE"
        assert reservation.status == current
    else:
        assert response.status_code == http.HTTP_409_CONFLICT, response.data
        assert response.data["error"] == "INVALID_STATUS_TRANSITION"
        assert reservation.status == current


def test_transition_table_covers_every_combination():
    assert len(ALL_CASES) == 2 * 6 * 6


# ---------- time rules ----------


@pytest.mark.parametrize(
    ("days_before_check_in", "allowed"),
    [(10, True), (3, True), (2, True), (1, False), (0, False)],
)
def test_cancellation_deadline(make_reservation, days_before_check_in, allowed):
    reservation, clients = make_reservation(S.CONFIRMED, start=days_before_check_in)

    response = clients["renter"].patch(status_url(reservation.id), {"status": S.CANCELED})

    if allowed:
        assert response.status_code == http.HTTP_200_OK
    else:
        assert response.status_code == http.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "CANT_BE_CANCELED"


@pytest.mark.parametrize(("check_in_offset", "allowed"), [(1, False), (0, True), (-2, True)])
def test_check_in_not_before_check_in_day(make_reservation, check_in_offset, allowed):
    reservation, clients = make_reservation(S.CONFIRMED, start=check_in_offset)

    response = clients["lessor"].patch(status_url(reservation.id), {"status": S.CHECKED_IN})

    if allowed:
        assert response.status_code == http.HTTP_200_OK
    else:
        assert response.status_code == http.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "CHECK_IN_TOO_EARLY"


@pytest.mark.parametrize(
    ("check_in_offset", "nights", "allowed"),
    [(-2, 3, True), (-3, 3, False), (-5, 3, False)],  # check-out: tomorrow, today, 2 days ago
)
def test_check_in_only_before_check_out_day(
    make_reservation, reservation_factory, auth_client_factory, check_in_offset, nights, allowed
):
    reservation = reservation_factory(status=S.CONFIRMED, start=check_in_offset, nights=nights)
    client = auth_client_factory(reservation.listing.owner)

    response = client.patch(status_url(reservation.id), {"status": S.CHECKED_IN})

    if allowed:
        assert response.status_code == http.HTTP_200_OK
    else:
        assert response.status_code == http.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "CHECK_IN_TOO_LATE"


@pytest.mark.parametrize(("days_before_check_in", "allowed"), [(5, True), (1, True), (0, False)])
def test_lessor_cancels_confirmed_until_day_before_check_in(
    make_reservation, days_before_check_in, allowed
):
    reservation, clients = make_reservation(S.CONFIRMED, start=days_before_check_in)

    response = clients["lessor"].patch(status_url(reservation.id), {"status": S.CANCELED})

    reservation.refresh_from_db()
    if allowed:
        assert response.status_code == http.HTTP_200_OK
        assert response.data["canceled_by"] == "LESSOR"
        assert reservation.canceled_by == "LESSOR"
    else:
        assert response.status_code == http.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "LESSOR_CANT_CANCEL"
        assert reservation.status == S.CONFIRMED


def test_renter_cancellation_is_recorded(make_reservation):
    reservation, clients = make_reservation(S.PENDING)

    response = clients["renter"].patch(status_url(reservation.id), {"status": S.CANCELED})

    assert response.data["canceled_by"] == "RENTER"


# ---------- who may change ----------


def test_stranger_gets_404(make_reservation, user_factory, auth_client_factory):
    reservation, _ = make_reservation(S.PENDING)
    other_renter = auth_client_factory(user_factory(roles=["RENTER"]))
    other_lessor = auth_client_factory(user_factory(roles=["LESSOR"]))

    for client, target in ((other_renter, S.CANCELED), (other_lessor, S.CONFIRMED)):
        response = client.patch(status_url(reservation.id), {"status": target})
        assert response.status_code == http.HTTP_404_NOT_FOUND
        assert response.data["error"] == "RESERVATION_NOT_FOUND"

    reservation.refresh_from_db()
    assert reservation.status == S.PENDING


def test_anonymous_gets_401(api_client, make_reservation):
    reservation, _ = make_reservation(S.PENDING)

    response = api_client.patch(status_url(reservation.id), {"status": S.CANCELED})

    assert response.status_code == http.HTTP_401_UNAUTHORIZED


def test_unknown_reservation(make_reservation):
    _, clients = make_reservation(S.PENDING)

    response = clients["renter"].patch(status_url(999999), {"status": S.CANCELED})

    assert response.status_code == http.HTTP_404_NOT_FOUND


@pytest.mark.parametrize("payload", [{}, {"status": "DONE"}])
def test_invalid_status_value(make_reservation, payload):
    reservation, clients = make_reservation(S.PENDING)

    response = clients["renter"].patch(status_url(reservation.id), payload)

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "VALIDATION_ERROR"


# ---------- effects ----------


@pytest.mark.parametrize("freeing_status", [S.CANCELED, S.REJECTED])
def test_canceled_or_rejected_booking_frees_the_dates(
    make_reservation, renter, auth_client_factory, freeing_status
):
    reservation, clients = make_reservation(S.PENDING)
    role = "renter" if freeing_status == S.CANCELED else "lessor"
    clients[role].patch(status_url(reservation.id), {"status": freeing_status})

    response = auth_client_factory(renter).post(
        reverse("reservations:list"),
        {
            "listing_id": reservation.listing_id,
            "start_date": reservation.start_date.isoformat(),
            "end_date": reservation.end_date.isoformat(),
        },
    )

    assert response.status_code == http.HTTP_201_CREATED
    assert Reservation.objects.filter(listing=reservation.listing).count() == 2
