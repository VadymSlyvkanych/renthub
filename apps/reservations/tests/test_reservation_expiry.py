"""How far ahead one can book, and unanswered requests that expire."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import status as http

from apps.conftest import days_from_today
from apps.reservations.choices import ReservationStatus as S
from apps.reservations.constants.reservation_constants import (
    MAX_ADVANCE_DAYS,
    PENDING_RESPONSE_HOURS,
)
from apps.reservations.models import Reservation

pytestmark = pytest.mark.django_db

CREATE_URL = reverse("reservations:list")


def status_url(pk: int) -> str:
    return reverse("reservations:status", args=[pk])


def _age(reservation: Reservation, hours: float) -> Reservation:
    """Pretend the request was sent `hours` ago."""
    Reservation.objects.filter(pk=reservation.pk).update(
        created_at=timezone.now() - timedelta(hours=hours)
    )
    reservation.refresh_from_db()
    return reservation


def _book(client, listing_id: int, start: int, nights: int = 2):
    return client.post(
        CREATE_URL,
        {
            "listing_id": listing_id,
            "start_date": days_from_today(start).isoformat(),
            "end_date": days_from_today(start + nights).isoformat(),
        },
    )


# ---------- how far ahead ----------


@pytest.mark.parametrize(
    ("start", "allowed"), [(MAX_ADVANCE_DAYS, True), (MAX_ADVANCE_DAYS + 1, False)]
)
def test_booking_at_most_a_year_ahead(renter, auth_client_factory, listing_factory, start, allowed):
    response = _book(auth_client_factory(renter), listing_factory().id, start)

    if allowed:
        assert response.status_code == http.HTTP_201_CREATED, response.data
    else:
        assert response.status_code == http.HTTP_400_BAD_REQUEST
        assert response.data["error"] == "BOOKING_TOO_FAR_AHEAD"
        assert not Reservation.objects.exists()


# ---------- response deadline ----------


@pytest.mark.parametrize(
    ("start", "age_hours", "overdue"),
    [
        (10, 1, False),
        (10, PENDING_RESPONSE_HOURS - 1, False),
        (10, PENDING_RESPONSE_HOURS, True),  # 48 hours passed
        (0, 1, False),  # check-in today: still answerable today
        (-1, 1, True),  # check-in day is over
    ],
)
def test_overdue_rule_is_the_same_in_python_and_sql(reservation_factory, start, age_hours, overdue):
    reservation = _age(reservation_factory(start=start, status=S.PENDING), age_hours)

    assert reservation.is_overdue() is overdue
    assert Reservation.objects.overdue().filter(pk=reservation.pk).exists() is overdue


@pytest.mark.parametrize("status", [S.CONFIRMED, S.CANCELED, S.EXPIRED])
def test_only_pending_requests_become_overdue(reservation_factory, status):
    reservation = _age(reservation_factory(start=-1, status=status), PENDING_RESPONSE_HOURS * 2)

    assert not reservation.is_overdue()
    assert not Reservation.objects.overdue().exists()


@pytest.mark.parametrize(
    ("role", "target"),
    [("lessor", S.CONFIRMED), ("lessor", S.REJECTED), ("renter", S.CANCELED)],
)
def test_overdue_request_expires_instead_of_changing(
    reservation_factory, auth_client_factory, role, target
):
    reservation = _age(reservation_factory(status=S.PENDING), PENDING_RESPONSE_HOURS + 1)
    user = reservation.user if role == "renter" else reservation.listing.owner

    response = auth_client_factory(user).patch(status_url(reservation.id), {"status": target})

    assert response.status_code == http.HTTP_409_CONFLICT
    assert response.data["error"] == "RESERVATION_EXPIRED"
    reservation.refresh_from_db()
    assert reservation.status == S.EXPIRED  # saved despite the error


def test_request_cannot_be_confirmed_after_check_in_day(reservation_factory, auth_client_factory):
    reservation = reservation_factory(start=-1, status=S.PENDING)  # sent just now, but too late

    response = auth_client_factory(reservation.listing.owner).patch(
        status_url(reservation.id), {"status": S.CONFIRMED}
    )

    assert response.data["error"] == "RESERVATION_EXPIRED"


def test_request_can_be_confirmed_on_check_in_day(reservation_factory, auth_client_factory):
    reservation = reservation_factory(start=0, status=S.PENDING)

    response = auth_client_factory(reservation.listing.owner).patch(
        status_url(reservation.id), {"status": S.CONFIRMED}
    )

    assert response.status_code == http.HTTP_200_OK


def test_overdue_request_frees_its_dates(
    reservation_factory, renter, auth_client_factory, listing_factory
):
    listing = listing_factory()
    unanswered = _age(
        reservation_factory(listing=listing, start=10, nights=3), PENDING_RESPONSE_HOURS + 1
    )

    response = _book(auth_client_factory(renter), listing.id, start=10, nights=3)

    assert response.status_code == http.HTTP_201_CREATED, response.data
    unanswered.refresh_from_db()
    assert unanswered.status == S.PENDING  # the command has not run yet: rule applied on read


def test_fresh_request_still_holds_its_dates(
    reservation_factory, renter, auth_client_factory, listing_factory
):
    listing = listing_factory()
    reservation_factory(listing=listing, start=10, nights=3)

    response = _book(auth_client_factory(renter), listing.id, start=11)

    assert response.status_code == http.HTTP_409_CONFLICT


def test_expire_command_marks_only_overdue_requests(reservation_factory):
    old = _age(reservation_factory(status=S.PENDING), PENDING_RESPONSE_HOURS + 1)
    past_check_in = reservation_factory(start=-1, status=S.PENDING)
    fresh = reservation_factory(status=S.PENDING)
    confirmed = _age(reservation_factory(status=S.CONFIRMED), PENDING_RESPONSE_HOURS + 1)
    out = StringIO()

    call_command("expire_reservations", stdout=out)

    assert out.getvalue().strip() == "expired: 2"
    statuses = {r.pk: r.status for r in Reservation.objects.all()}
    assert statuses == {
        old.pk: S.EXPIRED,
        past_check_in.pk: S.EXPIRED,
        fresh.pk: S.PENDING,
        confirmed.pk: S.CONFIRMED,
    }


# ---------- canceled_by in the database ----------


@pytest.mark.parametrize(
    ("status", "canceled_by"),
    [
        (S.CANCELED, ""),  # who canceled is required
        (S.CANCELED, "renter"),  # exact value only (MySQL collation ignores case)
        (S.CANCELED, "ADMIN"),
        (S.PENDING, "RENTER"),  # only canceled bookings have it
    ],
)
def test_db_checks_canceled_by(reservation_factory, status, canceled_by):
    reservation = reservation_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Reservation.objects.filter(pk=reservation.pk).update(status=status, canceled_by=canceled_by)
