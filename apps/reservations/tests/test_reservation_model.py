from datetime import timedelta
from decimal import Decimal

import pytest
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
