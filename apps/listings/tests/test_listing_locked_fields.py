"""Once a listing has bookings or reviews, what the housing *is* can't change:
otherwise old reviews would describe another place."""

import pytest
from django.urls import reverse
from rest_framework import status

from apps.reservations.choices import ReservationStatus as S

pytestmark = pytest.mark.django_db


def detail_url(pk: int) -> str:
    return reverse("listings:detail", args=[pk])


@pytest.fixture
def owner_client(lessor, auth_client_factory):
    return auth_client_factory(lessor)


@pytest.fixture
def booked_listing(lessor, listing_factory, reservation_factory):
    listing = listing_factory(owner=lessor)
    reservation_factory(listing=listing, status=S.CONFIRMED)
    return listing


LOCKED_CHANGES = [
    {"property_type": "HOUSE"},
    {"rooms": 7},
    {"address": {"city": "München"}},
    {"address": {"postal_code": "80331"}},
]


@pytest.mark.parametrize("change", LOCKED_CHANGES)
def test_locked_fields_cannot_change_once_booked(owner_client, booked_listing, change):
    response = owner_client.patch(detail_url(booked_listing.id), change)

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"] == "LISTING_FIELDS_LOCKED"
    booked_listing.refresh_from_db()
    assert booked_listing.property_type == "APARTMENT"
    assert booked_listing.address.city != "München"


@pytest.mark.parametrize("change", LOCKED_CHANGES)
def test_locked_fields_can_change_before_any_booking(owner_client, lessor, listing_factory, change):
    listing = listing_factory(owner=lessor)

    response = owner_client.patch(detail_url(listing.id), change)

    assert response.status_code == status.HTTP_200_OK, response.data


def test_other_fields_stay_editable(owner_client, booked_listing):
    response = owner_client.patch(
        detail_url(booked_listing.id),
        {"title": "Renovated loft", "description": "New kitchen.", "price": "150.00"},
    )

    assert response.status_code == status.HTTP_200_OK, response.data
    assert response.data["title"] == "Renovated loft"


def test_sending_current_values_is_not_a_change(owner_client, booked_listing):
    address = booked_listing.address

    response = owner_client.patch(
        detail_url(booked_listing.id),
        {
            "property_type": booked_listing.property_type,
            "rooms": booked_listing.rooms,
            "address": {"city": address.city, "postal_code": address.postal_code},
            "title": "Same place, new title",
        },
    )

    assert response.status_code == status.HTTP_200_OK, response.data


@pytest.mark.parametrize("freed", [S.CANCELED, S.REJECTED, S.EXPIRED])
def test_bookings_that_never_happened_do_not_lock(
    owner_client, lessor, listing_factory, reservation_factory, freed
):
    listing = listing_factory(owner=lessor)
    reservation_factory(listing=listing, status=freed)

    response = owner_client.patch(detail_url(listing.id), {"rooms": 7})

    assert response.status_code == status.HTTP_200_OK, response.data


@pytest.mark.parametrize("held", [S.PENDING, S.CHECKED_IN])
def test_requests_and_past_stays_lock_too(
    owner_client, lessor, listing_factory, reservation_factory, held
):
    listing = listing_factory(owner=lessor)
    reservation_factory(listing=listing, start=-10, status=held)

    response = owner_client.patch(detail_url(listing.id), {"rooms": 7})

    assert response.status_code == status.HTTP_409_CONFLICT


def test_admin_shows_locked_fields_read_only(client, user_factory, booked_listing):
    client.force_login(user_factory(is_staff=True, is_superuser=True))

    response = client.get(reverse("admin:listings_listing_change", args=[booked_listing.id]))

    form_fields = response.context["adminform"].form.fields
    assert "property_type" not in form_fields
    assert "rooms" not in form_fields
    assert "title" in form_fields
    address_form = response.context["inline_admin_formsets"][0].formset.forms[0]
    assert "city" not in address_form.fields
