from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status

from apps.conftest import days_from_today
from apps.reservations.admin import ReservationAdmin
from apps.reservations.constants.reservation_constants import MAX_NIGHTS
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

URL = reverse("reservations:list")


def _book(client, listing_id, nights, start=10):
    return client.post(
        URL,
        {
            "listing_id": listing_id,
            "start_date": days_from_today(start).isoformat(),
            "end_date": days_from_today(start + nights).isoformat(),
        },
    )


# ---------- API ----------


def test_booking_stores_price_per_night_and_total(renter, auth_client_factory, listing_factory):
    listing = listing_factory(price=Decimal("75.50"))

    response = _book(auth_client_factory(renter), listing.id, nights=7)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["price_per_night"] == "75.50"
    assert response.data["total_price"] == "528.50"  # 75.50 x 7, exact in Decimal
    reservation = Reservation.objects.get(pk=response.data["id"])
    assert reservation.total_price == reservation.price_per_night * reservation.nights


def test_both_amounts_are_a_snapshot(renter, auth_client_factory, listing_factory):
    listing = listing_factory(price=Decimal("95.00"))
    reservation_id = _book(auth_client_factory(renter), listing.id, nights=3).data["id"]

    listing.price = Decimal("120.00")
    listing.save()

    reservation = Reservation.objects.get(pk=reservation_id)
    assert (reservation.price_per_night, reservation.total_price) == (
        Decimal("95.00"),
        Decimal("285.00"),
    )


def test_longest_allowed_stay(renter, auth_client_factory, listing_factory):
    response = _book(auth_client_factory(renter), listing_factory().id, nights=MAX_NIGHTS)

    assert response.status_code == status.HTTP_201_CREATED


def test_too_long_stay_is_rejected(renter, auth_client_factory, listing_factory):
    response = _book(auth_client_factory(renter), listing_factory().id, nights=MAX_NIGHTS + 1)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "STAY_TOO_LONG"
    assert not Reservation.objects.exists()


def test_highest_price_for_longest_stay_fits_the_total(
    renter, auth_client_factory, listing_factory
):
    """Before the limit, a long expensive stay overflowed total_price (500 in MySQL)."""
    listing = listing_factory(price=Decimal("99999999.99"))

    response = _book(auth_client_factory(renter), listing.id, nights=MAX_NIGHTS)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["total_price"] == "8999999999.10"


# ---------- model validation ----------


def test_clean_rejects_total_that_does_not_match(reservation_factory):
    reservation = reservation_factory(nights=3)
    reservation.total_price += Decimal("0.01")

    with pytest.raises(ValidationError) as exc_info:
        reservation.full_clean()

    assert "total_price" in exc_info.value.message_dict


def test_clean_accepts_matching_total(reservation_factory):
    reservation_factory(nights=3).full_clean()


def test_clean_rejects_too_long_stay(reservation_factory):
    reservation = reservation_factory(nights=3)
    reservation.end_date = reservation.start_date + timedelta(days=MAX_NIGHTS + 1)
    reservation.total_price = reservation.price_per_night * (MAX_NIGHTS + 1)

    with pytest.raises(ValidationError) as exc_info:
        reservation.full_clean()

    assert "end_date" in exc_info.value.message_dict


@pytest.mark.parametrize("field", ["price_per_night", "total_price"])
def test_amount_validators(reservation_factory, field):
    reservation = reservation_factory()
    setattr(reservation, field, Decimal("0"))

    with pytest.raises(ValidationError) as exc_info:
        reservation.full_clean()

    assert field in exc_info.value.message_dict


def test_db_rejects_non_positive_price_per_night(reservation_factory):
    reservation = reservation_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.filter(pk=reservation.pk).update(price_per_night=0)


def test_amounts_are_read_only_in_admin():
    assert {"price_per_night", "total_price"} <= set(ReservationAdmin.readonly_fields)
