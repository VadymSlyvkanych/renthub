from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from apps.conftest import days_from_today
from apps.reservations.choices import ReservationStatus as S
from apps.reservations.constants.reservation_constants import (
    MAX_ADVANCE_DAYS,
    MAX_NIGHTS,
    PENDING_RESPONSE_HOURS,
)
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

URL = reverse("reservations:booked-dates")


def _periods(response):
    assert response.status_code == status.HTTP_200_OK, response.data
    return [(p["start_date"], p["end_date"]) for p in response.data["periods"]]


def _period(start: int, nights: int) -> tuple[str, str]:
    return days_from_today(start).isoformat(), days_from_today(start + nights).isoformat()


def test_shows_occupied_periods_in_order(api_client, listing_factory, reservation_factory):
    listing = listing_factory()
    reservation_factory(listing=listing, start=20, nights=2, status=S.CONFIRMED)
    reservation_factory(listing=listing, start=5, nights=3)  # PENDING, fresh
    reservation_factory(start=5)  # another listing

    response = api_client.get(URL, {"listing_id": listing.id})

    assert _periods(response) == [_period(5, 3), _period(20, 2)]
    assert response.data["listing_id"] == listing.id
    assert response.data["from_date"] == days_from_today(0).isoformat()
    assert response.data["to_date"] == days_from_today(MAX_ADVANCE_DAYS + MAX_NIGHTS).isoformat()
    assert response.data["last_check_in"] == days_from_today(MAX_ADVANCE_DAYS).isoformat()
    assert response.data["max_nights"] == MAX_NIGHTS


def test_only_dates_no_private_data(api_client, listing_factory, reservation_factory):
    listing = listing_factory()
    reservation_factory(listing=listing, start=5)

    period = api_client.get(URL, {"listing_id": listing.id}).data["periods"][0]

    assert set(period) == {"start_date", "end_date"}


@pytest.mark.parametrize("freed", [S.CANCELED, S.REJECTED, S.EXPIRED])
def test_freed_bookings_are_not_shown(api_client, listing_factory, reservation_factory, freed):
    listing = listing_factory()
    reservation_factory(listing=listing, start=5, status=freed)

    assert _periods(api_client.get(URL, {"listing_id": listing.id})) == []


def test_overdue_request_is_not_shown(api_client, listing_factory, reservation_factory):
    """Same rule as the overlap check: an unanswered request frees its dates."""
    listing = listing_factory()
    request = reservation_factory(listing=listing, start=5)
    Reservation.objects.filter(pk=request.pk).update(
        created_at=timezone.now() - timedelta(hours=PENDING_RESPONSE_HOURS + 1)
    )

    assert _periods(api_client.get(URL, {"listing_id": listing.id})) == []


def test_current_stay_is_shown_past_stays_are_not(api_client, listing_factory, reservation_factory):
    listing = listing_factory()
    reservation_factory(listing=listing, start=-2, nights=4, status=S.CHECKED_IN)  # now
    reservation_factory(listing=listing, start=-10, nights=3, status=S.CHECKED_IN)  # past
    reservation_factory(listing=listing, start=-5, nights=5, status=S.CHECKED_IN)  # left today

    assert _periods(api_client.get(URL, {"listing_id": listing.id})) == [_period(-2, 4)]


def test_calendar_agrees_with_booking(
    api_client, renter, auth_client_factory, listing_factory, reservation_factory
):
    """Dates shown as free can be booked, dates shown as occupied can't."""
    listing = listing_factory()
    reservation_factory(listing=listing, start=10, nights=3, status=S.CONFIRMED)
    (start, end) = _periods(api_client.get(URL, {"listing_id": listing.id}))[0]
    client = auth_client_factory(renter)

    occupied = client.post(
        reverse("reservations:list"),
        {"listing_id": listing.id, "start_date": start, "end_date": end},
    )
    back_to_back = client.post(
        reverse("reservations:list"),
        {"listing_id": listing.id, "start_date": end, "end_date": days_from_today(15).isoformat()},
    )

    assert occupied.status_code == status.HTTP_409_CONFLICT
    assert back_to_back.status_code == status.HTTP_201_CREATED


def test_hidden_listing_only_for_owner(api_client, listing_factory, auth_client_factory, lessor):
    hidden = listing_factory(owner=lessor, is_active=False)

    assert api_client.get(URL, {"listing_id": hidden.id}).status_code == 404
    owner = auth_client_factory(lessor)
    assert owner.get(URL, {"listing_id": hidden.id}).status_code == status.HTTP_200_OK


@pytest.mark.parametrize("query", [{}, {"listing_id": "abc"}, {"listing_id": "0"}])
def test_listing_id_is_required(api_client, query):
    response = api_client.get(URL, query)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "listing_id" in response.data["detail"]


def test_unknown_listing_is_404(api_client):
    response = api_client.get(URL, {"listing_id": 999999})

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data["error"] == "LISTING_NOT_FOUND"


def test_query_count(api_client, listing_factory, reservation_factory, django_assert_num_queries):
    listing = listing_factory()
    for start in (5, 10, 20):
        reservation_factory(listing=listing, start=start, nights=2, status=S.CONFIRMED)

    with django_assert_num_queries(2):  # the listing (visibility) + the periods
        api_client.get(URL, {"listing_id": listing.id})
