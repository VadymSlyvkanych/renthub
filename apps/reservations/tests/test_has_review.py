import pytest
from django.urls import reverse

from apps.conftest import days_from_today
from apps.reservations.choices import ReservationStatus as S
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db


def test_has_review_flag(reservation_factory, auth_client_factory, renter):
    reviewed = reservation_factory(user=renter, start=-10, nights=2, status=S.CHECKED_IN)
    not_reviewed = reservation_factory(user=renter, start=-20, nights=2, status=S.CHECKED_IN)
    Review.objects.create(
        reservation=reviewed, listing=reviewed.listing, user=renter, rating=5, comment="ok"
    )

    results = auth_client_factory(renter).get(reverse("reservations:my")).data["results"]

    flags = {item["id"]: item["has_review"] for item in results}
    assert flags == {reviewed.id: True, not_reviewed.id: False}


def test_new_reservation_has_no_review(renter, auth_client_factory, listing_factory):
    response = auth_client_factory(renter).post(
        reverse("reservations:list"),
        {
            "listing_id": listing_factory().id,
            "start_date": days_from_today(5).isoformat(),
            "end_date": days_from_today(7).isoformat(),
        },
    )

    assert response.data["has_review"] is False
