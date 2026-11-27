from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework import status

from apps.common.constants import error_codes
from apps.conftest import days_from_today
from apps.reservations.choices import ReservationStatus
from apps.reservations.models import Reservation
from apps.reservations.services import ReservationService
from apps.users.choices import RoleChoices

pytestmark = pytest.mark.django_db

URL = reverse("reservations:list")


@pytest.fixture
def listing(listing_factory):
    return listing_factory(price=Decimal("80.00"))


@pytest.fixture
def renter_client(renter, auth_client_factory):
    return auth_client_factory(renter)


def _book(client, listing_id, start: int, end: int):
    """Book with dates given as offsets in days from today."""
    return client.post(
        URL,
        {
            "listing_id": listing_id,
            "start_date": days_from_today(start).isoformat(),
            "end_date": days_from_today(end).isoformat(),
        },
    )


# ---------- success ----------


def test_renter_books_listing(renter_client, renter, listing):
    response = _book(renter_client, listing.id, 10, 13)

    assert response.status_code == status.HTTP_201_CREATED
    data = response.data
    assert data["status"] == ReservationStatus.PENDING
    assert data["nights"] == 3
    assert data["total_price"] == "240.00"
    assert data["listing"] == {"id": listing.id, "title": listing.title}
    assert Reservation.objects.get(pk=data["id"]).user == renter


def test_check_in_today_is_allowed(renter_client, listing):
    assert _book(renter_client, listing.id, 0, 1).status_code == status.HTTP_201_CREATED


def test_total_price_is_a_snapshot(renter_client, listing):
    reservation_id = _book(renter_client, listing.id, 10, 12).data["id"]

    listing.price = Decimal("999.00")
    listing.save()

    assert Reservation.objects.get(pk=reservation_id).total_price == Decimal("160.00")


# ---------- permissions ----------


def test_lessor_cannot_book(lessor, auth_client_factory, listing):
    response = _book(auth_client_factory(lessor), listing.id, 10, 12)

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["error"] == error_codes.PERMISSION_DENIED


def test_anonymous_cannot_book(api_client, listing):
    assert _book(api_client, listing.id, 10, 12).status_code == status.HTTP_401_UNAUTHORIZED


def test_cannot_book_own_listing(user_factory, auth_client_factory, listing_factory):
    both_roles = user_factory(roles=[RoleChoices.RENTER, RoleChoices.LESSOR])
    own = listing_factory(owner=both_roles)

    response = _book(auth_client_factory(both_roles), own.id, 10, 12)

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["error"] == "CANNOT_BOOK_OWN_LISTING"


def test_cannot_book_hidden_listing(renter_client, listing_factory):
    hidden = listing_factory(is_active=False)

    response = _book(renter_client, hidden.id, 10, 12)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data["error"] == "LISTING_NOT_FOUND"


def test_cannot_book_unknown_listing(renter_client):
    response = _book(renter_client, 999999, 10, 12)

    assert response.status_code == status.HTTP_404_NOT_FOUND


# ---------- date rules ----------


@pytest.mark.parametrize(("start", "end"), [(-1, 2), (-5, -2)])
def test_dates_in_past(renter_client, listing, start, end):
    response = _book(renter_client, listing.id, start, end)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "DATE_IN_PAST"


@pytest.mark.parametrize(("start", "end"), [(10, 10), (10, 9)])
def test_start_must_be_before_end(renter_client, listing, start, end):
    response = _book(renter_client, listing.id, start, end)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "START_DATE_GREATER_END_DATE"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"listing_id": 1, "start_date": "2026-13-01", "end_date": "2026-12-05"},
        {"listing_id": "abc", "start_date": "2027-01-01", "end_date": "2027-01-05"},
    ],
)
def test_invalid_payload(renter_client, payload):
    response = renter_client.post(URL, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == error_codes.VALIDATION_ERROR


# ---------- overlap ----------
# Existing booking: check-in day 10, check-out day 15 (nights 10..14).


@pytest.mark.parametrize(
    ("start", "end", "description"),
    [
        (10, 15, "same dates"),
        (11, 14, "inside"),
        (8, 17, "covers it"),
        (8, 11, "overlaps the start"),
        (14, 18, "overlaps the end"),
        (9, 11, "one night overlap at start"),
        (14, 15, "last night only"),
    ],
)
def test_overlapping_dates_are_rejected(
    renter_client, listing, reservation_factory, start, end, description
):
    reservation_factory(listing=listing, start=10, nights=5)

    response = _book(renter_client, listing.id, start, end)

    assert response.status_code == status.HTTP_409_CONFLICT, description
    assert response.data["error"] == "DATE_IS_OCCUPIED"


@pytest.mark.parametrize(
    ("start", "end", "description"),
    [
        (5, 10, "check-out on their check-in day"),
        (15, 20, "check-in on their check-out day"),
        (2, 6, "well before"),
        (20, 25, "well after"),
    ],
)
def test_adjacent_dates_are_allowed(
    renter_client, listing, reservation_factory, start, end, description
):
    reservation_factory(listing=listing, start=10, nights=5)

    response = _book(renter_client, listing.id, start, end)

    assert response.status_code == status.HTTP_201_CREATED, description


@pytest.mark.parametrize(
    ("existing_status", "blocks"),
    [
        (ReservationStatus.PENDING, True),
        (ReservationStatus.CONFIRMED, True),
        (ReservationStatus.CHECKED_IN, True),
        (ReservationStatus.CANCELED, False),
        (ReservationStatus.REJECTED, False),
    ],
)
def test_only_active_bookings_block_dates(
    renter_client, listing, reservation_factory, existing_status, blocks
):
    reservation_factory(listing=listing, start=10, nights=5, status=existing_status)

    response = _book(renter_client, listing.id, 10, 15)

    expected = status.HTTP_409_CONFLICT if blocks else status.HTTP_201_CREATED
    assert response.status_code == expected


def test_same_dates_on_another_listing_are_allowed(
    renter_client, listing, listing_factory, reservation_factory
):
    reservation_factory(listing=listing, start=10, nights=5)

    response = _book(renter_client, listing_factory().id, 10, 15)

    assert response.status_code == status.HTTP_201_CREATED


def test_failed_booking_creates_nothing(renter_client, listing, reservation_factory):
    reservation_factory(listing=listing, start=10, nights=5)

    _book(renter_client, listing.id, 12, 13)

    assert Reservation.objects.count() == 1


# ---------- service ----------


def test_total_price_calculation(listing_factory):
    listing = listing_factory(price=Decimal("75.50"))

    total = ReservationService.calculate_total_price(
        listing, days_from_today(1), days_from_today(8)
    )

    assert total == Decimal("528.50")


def test_overlap_check_runs_under_listing_lock(renter, listing, monkeypatch):
    calls = []
    service = ReservationService()
    monkeypatch.setattr(service.repository, "lock_listing", lambda pk: calls.append(("lock", pk)))
    original = service.repository.has_overlap
    monkeypatch.setattr(
        service.repository,
        "has_overlap",
        lambda *args: calls.append(("check", args[0])) or original(*args),
    )

    service.create(renter, listing.id, days_from_today(3), days_from_today(5))

    assert calls == [("lock", listing.id), ("check", listing.id)]
