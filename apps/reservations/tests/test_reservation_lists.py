from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status as http

from apps.reservations.choices import ReservationStatus as S
from apps.reservations.constants.reservation_constants import PENDING_RESPONSE_HOURS
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

MY_URL = reverse("reservations:my")
INCOMING_URL = reverse("reservations:incoming")


def _ids(response):
    assert response.status_code == http.HTTP_200_OK, response.data
    return [item["id"] for item in response.data["results"]]


# ---------- my reservations (renter) ----------


@pytest.fixture
def renter_history(renter, reservation_factory):
    """Renter's bookings in every situation (start/nights are offsets from today)."""
    make = reservation_factory
    unanswered = make(user=renter, start=25, status=S.PENDING)
    Reservation.objects.filter(pk=unanswered.pk).update(
        created_at=timezone.now() - timedelta(hours=PENDING_RESPONSE_HOURS + 1)
    )
    return {
        "upcoming_pending": make(user=renter, start=20, status=S.PENDING),
        # Overdue, not yet marked EXPIRED by the command: already not active.
        "unanswered": unanswered,
        "expired": make(user=renter, start=35, status=S.EXPIRED),
        "upcoming_confirmed": make(user=renter, start=5, status=S.CONFIRMED),
        "staying_now": make(user=renter, start=-1, nights=3, status=S.CHECKED_IN),
        "checkout_today": make(user=renter, start=-3, nights=3, status=S.CHECKED_IN),
        "past_stay": make(user=renter, start=-10, nights=2, status=S.CHECKED_IN),
        "canceled": make(user=renter, start=30, status=S.CANCELED),
        "rejected": make(user=renter, start=40, status=S.REJECTED),
    }


def _keys(history, response):
    by_id = {reservation.id: key for key, reservation in history.items()}
    return [by_id[pk] for pk in _ids(response)]


def test_active_reservations_soonest_first(renter, auth_client_factory, renter_history):
    response = auth_client_factory(renter).get(MY_URL, {"state": "active"})

    assert _keys(renter_history, response) == [
        "staying_now",
        "upcoming_confirmed",
        "upcoming_pending",
    ]


def test_completed_reservations_newest_first(renter, auth_client_factory, renter_history):
    response = auth_client_factory(renter).get(MY_URL, {"state": "completed"})

    assert _keys(renter_history, response) == [
        "rejected",
        "expired",
        "canceled",
        "unanswered",
        "checkout_today",
        "past_stay",
    ]


def test_all_reservations_without_state(renter, auth_client_factory, renter_history):
    response = auth_client_factory(renter).get(MY_URL)

    assert response.data["count"] == len(renter_history)


def test_my_reservations_exclude_other_users(renter, auth_client_factory, reservation_factory):
    reservation_factory()  # someone else's

    assert _ids(auth_client_factory(renter).get(MY_URL)) == []


def test_invalid_state(renter, auth_client_factory):
    response = auth_client_factory(renter).get(MY_URL, {"state": "future"})

    assert response.status_code == http.HTTP_400_BAD_REQUEST


def test_my_reservations_require_auth(api_client):
    assert api_client.get(MY_URL).status_code == http.HTTP_401_UNAUTHORIZED


def test_my_reservations_query_count(
    renter, auth_client_factory, renter_history, django_assert_num_queries
):
    client = auth_client_factory(renter)

    with django_assert_num_queries(3):  # auth user + COUNT + SELECT with joins
        client.get(MY_URL)


# ---------- incoming (lessor) ----------


def test_incoming_pending_first_then_by_date(
    lessor, auth_client_factory, listing_factory, reservation_factory
):
    listing = listing_factory(owner=lessor)
    other_listing = listing_factory(owner=lessor)
    make = reservation_factory
    confirmed_late = make(listing=listing, start=30, status=S.CONFIRMED)
    pending_late = make(listing=other_listing, start=20, status=S.PENDING)
    pending_soon = make(listing=listing, start=5, status=S.PENDING)
    rejected = make(listing=listing, start=1, nights=1, status=S.REJECTED)
    checked_in = make(listing=listing, start=-1, nights=1, status=S.CHECKED_IN)
    canceled = make(listing=other_listing, start=2, nights=1, status=S.CANCELED)
    make(start=3)  # someone else's listing

    response = auth_client_factory(lessor).get(INCOMING_URL)

    assert _ids(response) == [
        pending_soon.id,
        pending_late.id,
        confirmed_late.id,
        rejected.id,
        checked_in.id,
        canceled.id,
    ]


def test_incoming_filter_by_status(
    lessor, auth_client_factory, listing_factory, reservation_factory
):
    listing = listing_factory(owner=lessor)
    pending = reservation_factory(listing=listing, status=S.PENDING)
    reservation_factory(listing=listing, start=30, status=S.CONFIRMED)

    response = auth_client_factory(lessor).get(INCOMING_URL, {"status": "PENDING"})

    assert _ids(response) == [pending.id]


def test_incoming_shows_guest(lessor, auth_client_factory, listing_factory, reservation_factory):
    reservation = reservation_factory(listing=listing_factory(owner=lessor))

    item = auth_client_factory(lessor).get(INCOMING_URL).data["results"][0]

    guest = reservation.user
    assert item["guest"] == {
        "id": guest.id,
        "username": guest.username,
        "first_name": guest.first_name,
    }


def test_incoming_is_for_lessors_only(renter, auth_client_factory):
    response = auth_client_factory(renter).get(INCOMING_URL)

    assert response.status_code == http.HTTP_403_FORBIDDEN
    assert response.data["error"] == "NOT_LESSOR"


# ---------- detail ----------


def test_detail_visible_to_renter_and_owner(auth_client_factory, reservation_factory):
    reservation = reservation_factory()
    url = reverse("reservations:detail", args=[reservation.id])

    for user in (reservation.user, reservation.listing.owner):
        response = auth_client_factory(user).get(url)
        assert response.status_code == http.HTTP_200_OK
        assert response.data["id"] == reservation.id


def test_detail_hidden_from_others(user_factory, auth_client_factory, reservation_factory):
    reservation = reservation_factory()
    url = reverse("reservations:detail", args=[reservation.id])

    for role in ("RENTER", "LESSOR"):
        response = auth_client_factory(user_factory(roles=[role])).get(url)
        assert response.status_code == http.HTTP_404_NOT_FOUND
