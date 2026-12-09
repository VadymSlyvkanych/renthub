import pytest
from django.urls import reverse

from apps.listings.models import Listing

pytestmark = pytest.mark.django_db

ADD_URL = reverse("admin:listings_listing_add")


@pytest.fixture
def admin_client_(client, user_factory):
    admin = user_factory(is_staff=True, is_superuser=True)
    client.force_login(admin)
    return client


def _form_data(owner_id, **overrides):
    data = {
        "owner": owner_id,
        "title": "Loft in Kreuzberg",
        "description": "Spacious loft with a balcony.",
        "price": "120.00",
        "rooms": "3",
        "property_type": "APARTMENT",
        "is_active": "on",
        # inline address (prefix = related_name "address")
        "address-TOTAL_FORMS": "1",
        "address-INITIAL_FORMS": "0",
        "address-MIN_NUM_FORMS": "1",
        "address-MAX_NUM_FORMS": "1",
        "address-0-federal_state": "BE",
        "address-0-city": "Berlin",
        "address-0-district": "Kreuzberg",
        "address-0-street": "Oranienstraße 5",
        "address-0-postal_code": "10999",
        # photos inline (read-only, uploads only via the API): just its management form
        "photos-TOTAL_FORMS": "0",
        "photos-INITIAL_FORMS": "0",
        "photos-MIN_NUM_FORMS": "0",
        "photos-MAX_NUM_FORMS": "1000",
    }
    data.update(overrides)
    return data


def test_listing_with_address_can_be_created_in_admin(admin_client_, lessor):
    response = admin_client_.post(ADD_URL, _form_data(lessor.id))

    assert response.status_code == 302, response.context["adminform"].form.errors
    listing = Listing.objects.get()
    assert listing.owner == lessor
    assert listing.address.city == "Berlin"


def test_admin_rejects_invalid_postal_code(admin_client_, lessor):
    response = admin_client_.post(ADD_URL, _form_data(lessor.id, **{"address-0-postal_code": "1"}))

    assert response.status_code == 200
    assert not Listing.objects.exists()


def test_admin_owner_choices_are_only_lessors(admin_client_, lessor, renter):
    response = admin_client_.get(ADD_URL)

    owners = response.context["adminform"].form.fields["owner"].queryset
    assert list(owners) == [lessor]
    assert renter not in owners


def test_admin_changelist_renders(admin_client_, listing_factory):
    listing_factory()

    response = admin_client_.get(reverse("admin:listings_listing_changelist"))

    assert response.status_code == 200
