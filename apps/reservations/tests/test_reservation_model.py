from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.reservations.choices import ReservationStatus
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db


def test_defaults_and_nights(reservation_factory):
    reservation = reservation_factory(nights=4)

    assert reservation.status == ReservationStatus.PENDING
    assert reservation.nights == 4


@pytest.mark.parametrize("nights", [0, -1])
def test_end_must_be_after_start(reservation_factory, listing_factory, renter, nights):
    listing = listing_factory()
    start = reservation_factory().start_date

    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.create(
            listing=listing,
            user=renter,
            start_date=start,
            end_date=start + timedelta(days=nights),
            total_price=Decimal("10"),
        )


def test_listing_with_reservations_is_protected(reservation_factory):
    reservation = reservation_factory()

    with pytest.raises(ProtectedError):
        reservation.listing.delete()


# ---------- database checks and clean() (paths that bypass the service) ----------


@pytest.mark.parametrize("value", ["ARCHIVED", "pending"])
def test_db_rejects_unknown_status(reservation_factory, value):
    reservation = reservation_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.filter(pk=reservation.pk).update(status=value)


def _copy_of(reservation: Reservation, **fields) -> Reservation:
    """Unsaved booking of the same listing and dates, as an admin form would build it."""
    data = {
        "listing": reservation.listing,
        "user": reservation.user,
        "start_date": reservation.start_date,
        "end_date": reservation.end_date,
        "price_per_night": reservation.price_per_night,
        "total_price": reservation.total_price,
        **fields,
    }
    return Reservation(**data)


def test_clean_rejects_overlapping_dates(reservation_factory, user_factory):
    existing = reservation_factory(start=10, nights=3)
    other = _copy_of(
        existing,
        user=user_factory(),
        start_date=existing.start_date + timedelta(days=2),
        end_date=existing.end_date + timedelta(days=2),
    )

    with pytest.raises(ValidationError, match="already booked"):
        other.full_clean()


def test_clean_allows_back_to_back_stay(reservation_factory):
    existing = reservation_factory(start=10, nights=3)
    nights = 2
    _copy_of(
        existing,
        start_date=existing.end_date,
        end_date=existing.end_date + timedelta(days=nights),
        total_price=existing.price_per_night * nights,
    ).full_clean()


@pytest.mark.parametrize("status", [ReservationStatus.CANCELED, ReservationStatus.REJECTED])
def test_clean_ignores_bookings_that_freed_their_dates(reservation_factory, status):
    existing = reservation_factory(status=status)

    _copy_of(existing).full_clean()


def test_clean_does_not_compare_reservation_with_itself(reservation_factory):
    reservation_factory().full_clean()


def test_clean_rejects_booking_own_listing(reservation_factory):
    existing = reservation_factory()
    own = _copy_of(existing, user=existing.listing.owner, start_date=existing.end_date)
    own.end_date = own.start_date + timedelta(days=1)
    own.total_price = own.price_per_night

    with pytest.raises(ValidationError) as exc_info:
        own.full_clean()

    assert "user" in exc_info.value.message_dict
