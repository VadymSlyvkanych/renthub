import pytest
from django.urls import reverse
from rest_framework import status

from apps.listings.models import Listing
from apps.reservations.choices import ReservationStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner_client(lessor, auth_client_factory):
    return auth_client_factory(lessor)


@pytest.mark.parametrize("reservation_status", list(ReservationStatus))
def test_listing_with_any_reservation_cannot_be_deleted(
    lessor, owner_client, listing_factory, reservation_factory, reservation_status
):
    listing = listing_factory(owner=lessor)
    reservation_factory(listing=listing, status=reservation_status)

    response = owner_client.delete(reverse("listings:detail", args=[listing.id]))

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"] == "LISTING_HAS_RESERVATIONS"
    assert "availability" in response.data["detail"]
    assert Listing.objects.filter(pk=listing.pk).exists()


def test_listing_with_reservations_can_still_be_hidden(
    lessor, owner_client, listing_factory, reservation_factory
):
    listing = listing_factory(owner=lessor)
    reservation_factory(listing=listing)

    response = owner_client.patch(
        reverse("listings:availability", args=[listing.id]), {"is_active": False}
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_active"] is False


def test_listing_without_reservations_is_deleted(lessor, owner_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = owner_client.delete(reverse("listings:detail", args=[listing.id]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
