"""What the API tells a client: the effective status, the actions available
right now and whether the stay can be reviewed (the client repeats no rules)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status as http

from apps.reservations.choices import ReservationStatus as S
from apps.reservations.constants.reservation_constants import PENDING_RESPONSE_HOURS
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

INCOMING_URL = reverse("reservations:incoming")
MY_URL = reverse("reservations:my")


def detail_url(pk: int) -> str:
    return reverse("reservations:detail", args=[pk])


def status_url(pk: int) -> str:
    return reverse("reservations:status", args=[pk])


def _overdue(reservation: Reservation) -> Reservation:
    Reservation.objects.filter(pk=reservation.pk).update(
        created_at=timezone.now() - timedelta(hours=PENDING_RESPONSE_HOURS + 1)
    )
    reservation.refresh_from_db()
    return reservation


@pytest.fixture
def clients(auth_client_factory):
    def make(reservation):
        return {
            "renter": auth_client_factory(reservation.user),
            "lessor": auth_client_factory(reservation.listing.owner),
        }

    return make


# ---------- effective status ----------


def test_overdue_request_is_shown_as_expired(reservation_factory, clients):
    reservation = _overdue(reservation_factory(status=S.PENDING))

    data = clients(reservation)["lessor"].get(detail_url(reservation.id)).data

    assert data["status"] == S.EXPIRED
    assert data["status_name"] == "Expired"
    assert data["available_actions"] == []
    reservation.refresh_from_db()
    assert reservation.status == S.PENDING  # only displayed: nothing was written


def test_incoming_filters_by_effective_status(
    lessor, auth_client_factory, listing_factory, reservation_factory
):
    listing = listing_factory(owner=lessor)
    fresh = reservation_factory(listing=listing, start=5, status=S.PENDING)
    overdue = _overdue(reservation_factory(listing=listing, start=20, status=S.PENDING))
    client = auth_client_factory(lessor)

    pending = client.get(INCOMING_URL, {"status": "PENDING"}).data["results"]
    expired = client.get(INCOMING_URL, {"status": "EXPIRED"}).data["results"]
    everything = client.get(INCOMING_URL).data["results"]

    assert [r["id"] for r in pending] == [fresh.id]
    assert [r["id"] for r in expired] == [overdue.id]
    # "needs action" first: the overdue request is no longer among them
    assert [r["id"] for r in everything] == [fresh.id, overdue.id]


# ---------- renter may withdraw a request ----------


@pytest.mark.parametrize("start", [0, 1])
def test_renter_withdraws_request_close_to_check_in(reservation_factory, clients, start):
    reservation = reservation_factory(start=start, status=S.PENDING)

    response = clients(reservation)["renter"].patch(
        status_url(reservation.id), {"status": S.CANCELED}
    )

    assert response.status_code == http.HTTP_200_OK, response.data


def test_confirmed_booking_keeps_the_two_day_deadline(reservation_factory, clients):
    reservation = reservation_factory(start=1, status=S.CONFIRMED)

    response = clients(reservation)["renter"].patch(
        status_url(reservation.id), {"status": S.CANCELED}
    )

    assert response.data["error"] == "CANT_BE_CANCELED"


# ---------- available_actions ----------


@pytest.mark.parametrize(
    ("status", "start", "role", "expected"),
    [
        (S.PENDING, 10, "renter", [S.CANCELED]),
        (S.PENDING, 10, "lessor", [S.CONFIRMED, S.REJECTED]),
        (S.CONFIRMED, 10, "renter", [S.CANCELED]),
        (S.CONFIRMED, 1, "renter", []),  # too late for the renter
        (S.CONFIRMED, 10, "lessor", [S.CANCELED]),  # check-in day not yet
        (S.CONFIRMED, 0, "lessor", [S.CHECKED_IN]),  # check-in day: no cancel any more
        (S.CHECKED_IN, -1, "lessor", []),
        (S.CANCELED, 10, "renter", []),
    ],
)
def test_available_actions(reservation_factory, clients, status, start, role, expected):
    reservation = reservation_factory(start=start, status=status)

    data = clients(reservation)[role].get(detail_url(reservation.id)).data

    assert data["available_actions"] == expected


ROLE_TARGETS = {
    "renter": [S.CANCELED],
    "lessor": [S.CONFIRMED, S.REJECTED, S.CHECKED_IN, S.CANCELED],
}


@pytest.mark.parametrize("status", [S.PENDING, S.CONFIRMED, S.CHECKED_IN, S.REJECTED])
@pytest.mark.parametrize("start", [-5, -1, 0, 1, 2, 10])
@pytest.mark.parametrize("role", ["renter", "lessor"])
def test_actions_match_what_the_server_allows(reservation_factory, clients, status, start, role):
    """For every role, status and date: an action is offered exactly when
    changing to it succeeds."""
    for target in ROLE_TARGETS[role]:
        reservation = reservation_factory(start=start, nights=3, status=status)
        client = clients(reservation)[role]
        offered = target in client.get(detail_url(reservation.id)).data["available_actions"]

        response = client.patch(status_url(reservation.id), {"status": target})

        assert offered == (response.status_code == http.HTTP_200_OK), (target, response.data)


# ---------- can_review ----------


def test_guest_of_finished_stay_can_review(reservation_factory, clients):
    stay = reservation_factory(start=-4, nights=3, status=S.CONFIRMED)

    data = clients(stay)["renter"].get(detail_url(stay.id)).data

    assert data["can_review"] is True


def test_cannot_review_twice_or_as_lessor_or_before_check_out(reservation_factory, clients):
    finished = reservation_factory(start=-4, nights=3, status=S.CHECKED_IN)
    future = reservation_factory(start=5, status=S.CONFIRMED)
    clients(finished)["renter"].post(
        reverse("reviews:list"), {"reservation_id": finished.id, "rating": 5, "comment": "ok"}
    )

    assert clients(finished)["renter"].get(detail_url(finished.id)).data["can_review"] is False
    assert clients(finished)["lessor"].get(detail_url(finished.id)).data["can_review"] is False
    assert clients(future)["renter"].get(detail_url(future.id)).data["can_review"] is False


def test_lists_carry_actions_without_extra_queries(
    renter, auth_client_factory, reservation_factory, django_assert_max_num_queries
):
    for start in (5, 10, 20):
        reservation_factory(user=renter, start=start)

    with django_assert_max_num_queries(4):  # auth user + count + page (+ savepoint)
        data = auth_client_factory(renter).get(MY_URL).data

    assert all(r["available_actions"] == [S.CANCELED] for r in data["results"])
