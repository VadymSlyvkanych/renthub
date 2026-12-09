import pytest
from django.urls import reverse
from rest_framework import status

from apps.common.constants import error_codes
from apps.listings.constants.listing_constants import DESCRIPTION_MAX_LENGTH
from apps.listings.models import Address, Listing
from apps.listings.serializers import ListingWriteSerializer

pytestmark = pytest.mark.django_db

LIST_URL = reverse("listings:list")
MY_URL = reverse("listings:my")


def detail_url(pk: int) -> str:
    return reverse("listings:detail", args=[pk])


def availability_url(pk: int) -> str:
    return reverse("listings:availability", args=[pk])


def _payload(**overrides):
    data = {
        "title": "Loft in Kreuzberg",
        "description": "Spacious loft with a balcony.",
        "price": "120.00",
        "rooms": 3,
        "property_type": "APARTMENT",
        "address": {
            "federal_state": "BE",
            "city": "Berlin",
            "district": "Kreuzberg",
            "street": "Oranienstraße 5",
            "postal_code": "10999",
        },
    }
    data.update(overrides)
    return data


@pytest.fixture
def lessor_client(lessor, auth_client_factory):
    return auth_client_factory(lessor)


@pytest.fixture
def renter_client(renter, auth_client_factory):
    return auth_client_factory(renter)


@pytest.fixture
def other_lessor_client(user_factory, auth_client_factory):
    return auth_client_factory(user_factory(roles=["LESSOR"]))


# ---------- create ----------


def test_lessor_creates_listing(lessor_client, lessor):
    response = lessor_client.post(LIST_URL, _payload(), format="json")

    assert response.status_code == status.HTTP_201_CREATED
    data = response.data
    assert data["title"] == "Loft in Kreuzberg"
    assert data["price"] == "120.00"
    assert data["is_active"] is True
    assert data["owner"] == {
        "id": lessor.id,
        "username": lessor.username,
        "first_name": lessor.first_name,
    }
    assert data["address"]["city"] == "Berlin"
    assert data["address"]["federal_state_name"] == "Berlin"
    assert data["property_type_name"] == "Apartment"
    assert Address.objects.filter(listing_id=data["id"]).exists()


def test_owner_is_taken_from_token_not_body(lessor_client, lessor, renter):
    response = lessor_client.post(LIST_URL, _payload(owner=renter.id), format="json")

    assert Listing.objects.get(pk=response.data["id"]).owner == lessor


def test_renter_cannot_create_listing(renter_client):
    response = renter_client.post(LIST_URL, _payload(), format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["error"] == error_codes.PERMISSION_DENIED
    assert not Listing.objects.exists()


def test_anonymous_cannot_create_listing(api_client):
    response = api_client.post(LIST_URL, _payload(), format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"price": "0"}, "price"),
        ({"price": "-5"}, "price"),
        ({"price": "123456789.00"}, "price"),  # too many digits
        ({"rooms": 0}, "rooms"),
        ({"rooms": 51}, "rooms"),
        ({"property_type": "CASTLE"}, "property_type"),
        ({"title": ""}, "title"),
        ({"description": "x" * (DESCRIPTION_MAX_LENGTH + 1)}, "description"),
        ({"address": None}, "address"),
    ],
)
def test_create_validation(lessor_client, overrides, field):
    response = lessor_client.post(LIST_URL, _payload(**overrides), format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == error_codes.VALIDATION_ERROR
    assert field in response.data["detail"]
    assert not Listing.objects.exists()


@pytest.mark.parametrize(
    ("address_overrides", "field"),
    [({"postal_code": "123"}, "postal_code"), ({"federal_state": "XX"}, "federal_state")],
)
def test_create_validates_address(lessor_client, address_overrides, field):
    payload = _payload()
    payload["address"].update(address_overrides)

    response = lessor_client.post(LIST_URL, payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.data["detail"]["address"]


def test_create_without_address_fails(lessor_client):
    payload = _payload()
    del payload["address"]

    response = lessor_client.post(LIST_URL, payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "address" in response.data["detail"]


# ---------- public list & detail ----------


def test_public_list_shows_only_active(api_client, listing_factory):
    active = listing_factory()
    listing_factory(is_active=False)

    response = api_client.get(LIST_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert [item["id"] for item in response.data["results"]] == [active.id]


def test_public_list_is_paginated(api_client, listing_factory):
    owner = listing_factory().owner
    for _ in range(4):
        listing_factory(owner=owner)

    response = api_client.get(LIST_URL, {"page_size": 2, "page": 2})

    assert response.data["count"] == 5
    assert len(response.data["results"]) == 2
    assert response.data["next"] and response.data["previous"]


def test_public_list_query_count_does_not_grow(
    api_client, listing_factory, django_assert_num_queries
):
    owner = listing_factory().owner
    for _ in range(5):
        listing_factory(owner=owner)

    with django_assert_num_queries(2):  # COUNT + one SELECT with owner & address joined
        api_client.get(LIST_URL)


def test_anyone_sees_active_listing(api_client, listing_factory):
    listing = listing_factory()

    response = api_client.get(detail_url(listing.id))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["id"] == listing.id


def test_inactive_listing_is_hidden_from_others(api_client, other_lessor_client, listing_factory):
    listing = listing_factory(is_active=False)

    for client in (api_client, other_lessor_client):
        response = client.get(detail_url(listing.id))
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error"] == "LISTING_NOT_FOUND"


def test_owner_sees_own_inactive_listing(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor, is_active=False)

    response = lessor_client.get(detail_url(listing.id))

    assert response.status_code == status.HTTP_200_OK


def test_unknown_listing_returns_404(api_client):
    response = api_client.get(detail_url(999999))

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data["error"] == "LISTING_NOT_FOUND"


# ---------- update ----------


def test_owner_updates_listing_partially(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)
    original_price = listing.price

    response = lessor_client.patch(
        detail_url(listing.id),
        {"title": "New title", "address": {"city": "Potsdam", "federal_state": "BB"}},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    listing.refresh_from_db()
    listing.address.refresh_from_db()
    assert listing.title == "New title"
    assert listing.price == original_price  # untouched fields stay as they were
    assert listing.address.city == "Potsdam"
    assert listing.address.street == "Invalidenstraße 10"


def test_patch_cannot_change_owner_or_availability(lessor, renter, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    lessor_client.patch(detail_url(listing.id), {"owner": renter.id, "is_active": False})

    listing.refresh_from_db()
    assert listing.owner == lessor
    assert listing.is_active is True


def test_other_lessor_cannot_update(other_lessor_client, listing_factory):
    listing = listing_factory()

    response = other_lessor_client.patch(detail_url(listing.id), {"title": "Hacked"})

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["error"] == error_codes.NOT_OWNER
    listing.refresh_from_db()
    assert listing.title != "Hacked"


def test_other_lessor_gets_404_for_inactive_listing(other_lessor_client, listing_factory):
    listing = listing_factory(is_active=False)

    response = other_lessor_client.patch(detail_url(listing.id), {"title": "Hacked"})

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_renter_cannot_update(renter_client, listing_factory):
    listing = listing_factory()

    response = renter_client.patch(detail_url(listing.id), {"title": "Hacked"})

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["error"] == error_codes.PERMISSION_DENIED


def test_anonymous_cannot_update(api_client, listing_factory):
    response = api_client.patch(detail_url(listing_factory().id), {"title": "x"})

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_update_validation(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.patch(
        detail_url(listing.id), {"price": "0", "address": {"postal_code": "1"}}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "price" in response.data["detail"]
    assert "postal_code" in response.data["detail"]["address"]


def test_put_is_not_allowed(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.put(detail_url(listing.id), _payload(), format="json")

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


# ---------- availability ----------


def test_owner_hides_and_shows_listing(lessor, lessor_client, api_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.patch(availability_url(listing.id), {"is_active": False})
    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_active"] is False
    assert api_client.get(LIST_URL).data["count"] == 0

    response = lessor_client.patch(availability_url(listing.id), {"is_active": True})
    assert response.data["is_active"] is True
    assert api_client.get(LIST_URL).data["count"] == 1


def test_availability_requires_is_active(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.patch(availability_url(listing.id), {})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "is_active" in response.data["detail"]


def test_other_lessor_cannot_change_availability(other_lessor_client, listing_factory):
    listing = listing_factory()

    response = other_lessor_client.patch(availability_url(listing.id), {"is_active": False})

    assert response.status_code == status.HTTP_403_FORBIDDEN
    listing.refresh_from_db()
    assert listing.is_active is True


def test_renter_cannot_change_availability(renter_client, listing_factory):
    response = renter_client.patch(availability_url(listing_factory().id), {"is_active": False})

    assert response.status_code == status.HTTP_403_FORBIDDEN


# ---------- delete ----------


def test_owner_deletes_listing(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.delete(detail_url(listing.id))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not Listing.objects.exists()
    assert not Address.objects.exists()


def test_other_lessor_cannot_delete(other_lessor_client, listing_factory):
    listing = listing_factory()

    response = other_lessor_client.delete(detail_url(listing.id))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Listing.objects.filter(pk=listing.pk).exists()


def test_renter_cannot_delete(renter_client, listing_factory):
    listing = listing_factory()

    response = renter_client.delete(detail_url(listing.id))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Listing.objects.filter(pk=listing.pk).exists()


# ---------- my listings ----------


def test_my_listings_include_inactive_and_exclude_others(lessor, lessor_client, listing_factory):
    active = listing_factory(owner=lessor)
    hidden = listing_factory(owner=lessor, is_active=False)
    listing_factory()  # someone else's

    response = lessor_client.get(MY_URL)

    assert response.status_code == status.HTTP_200_OK
    assert {item["id"] for item in response.data["results"]} == {active.id, hidden.id}


def test_my_listings_for_renter_is_empty(renter_client, listing_factory):
    listing_factory()

    response = renter_client.get(MY_URL)

    assert response.data["count"] == 0


def test_my_listings_requires_auth(api_client):
    assert api_client.get(MY_URL).status_code == status.HTTP_401_UNAUTHORIZED


def test_form_encoded_body_is_rejected(lessor, lessor_client, listing_factory):
    listing = listing_factory(owner=lessor)

    response = lessor_client.patch(availability_url(listing.id), {}, format="multipart")

    assert response.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    listing.refresh_from_db()
    assert listing.is_active is True


@pytest.mark.parametrize("instance", [None, "listing"])
def test_write_serializer_cannot_save_by_itself(listing_factory, instance):
    listing = listing_factory() if instance else None
    serializer = ListingWriteSerializer(listing, data=_payload())
    serializer.is_valid(raise_exception=True)

    with pytest.raises(NotImplementedError, match="ListingService"):
        serializer.save(owner=listing.owner if listing else None)
