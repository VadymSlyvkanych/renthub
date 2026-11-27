from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.analytics.models import ListingView, SearchQuery
from apps.common.management.commands.seed import DEMO_PASSWORD, LISTINGS, RESERVATIONS, USERS
from apps.listings.models import Listing
from apps.reservations.models import Reservation
from apps.reviews.models import Review
from apps.users.models import User

pytestmark = pytest.mark.django_db


def _seed(*args):
    call_command("seed", *args, verbosity=0, stdout=StringIO())


def test_seed_creates_demo_data():
    _seed()

    assert User.objects.filter(email__endswith="@demo.example.com").count() == len(USERS)
    assert Listing.objects.count() == len(LISTINGS)
    assert Reservation.objects.count() == len(RESERVATIONS)
    assert Review.objects.count() == 4
    assert ListingView.objects.exists()
    assert SearchQuery.objects.exists()


def test_seed_is_not_duplicated():
    _seed()
    _seed()

    assert Listing.objects.count() == len(LISTINGS)


def test_seed_reset_recreates_and_keeps_other_data(user_factory, listing_factory):
    own_user = user_factory(email="real@example.com")
    own_listing = listing_factory()
    _seed()

    _seed("--reset")

    assert User.objects.filter(pk=own_user.pk).exists()
    assert Listing.objects.filter(pk=own_listing.pk).exists()
    assert Listing.objects.count() == len(LISTINGS) + 1


def test_seeded_bookings_do_not_overlap():
    _seed()

    for reservation in Reservation.objects.exclude(status__in=["CANCELED", "REJECTED"]):
        overlapping = (
            Reservation.objects.filter(
                listing=reservation.listing,
                start_date__lt=reservation.end_date,
                end_date__gt=reservation.start_date,
            )
            .exclude(pk=reservation.pk)
            .exclude(status__in=["CANCELED", "REJECTED"])
        )
        assert not overlapping.exists()


def test_demo_users_can_log_in_and_see_data(api_client):
    _seed()

    login = api_client.post(
        reverse("users:login"), {"email": "anna@demo.example.com", "password": DEMO_PASSWORD}
    )
    assert login.status_code == 200
    assert login.data["user"]["roles"] == ["LESSOR"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
    incoming = api_client.get(reverse("reservations:incoming"), {"status": "PENDING"})
    assert incoming.data["count"] == 1

    popular = api_client.get(reverse("analytics:popular-listings")).data["results"]
    assert popular[0]["title"] == "Sunny loft in Kreuzberg"
    assert popular[0]["avg_rating"] == 4.5
