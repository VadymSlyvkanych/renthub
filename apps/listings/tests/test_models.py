from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.listings.choices import FederalState
from apps.listings.constants.listing_constants import DESCRIPTION_MAX_LENGTH
from apps.listings.models import Address, Listing

pytestmark = pytest.mark.django_db


def test_listing_with_address_is_created(listing_factory):
    listing = listing_factory(address={"city": "München", "federal_state": FederalState.BAYERN})

    listing.refresh_from_db()
    assert listing.is_active is True
    assert listing.created_at is not None
    assert listing.address.city == "München"
    assert listing.address.get_federal_state_display() == "Bayern"
    assert str(listing) == listing.title
    assert str(listing.address) == "Invalidenstraße 10, 10115 München"


def test_filtering_through_address_works(listing_factory):
    berlin = listing_factory()
    listing_factory(address={"city": "Hamburg", "federal_state": FederalState.HAMBURG})

    assert list(Listing.objects.filter(address__city__icontains="berl")) == [berlin]


def test_newest_listings_come_first(listing_factory):
    first = listing_factory()
    second = listing_factory()

    assert list(Listing.objects.all()) == [second, first]


@pytest.mark.parametrize(
    "fields",
    [
        {"price": Decimal("0")},
        {"price": Decimal("-10")},
        {"rooms": 0},
        {"rooms": 51},
        {"property_type": "CASTLE"},
        {"property_type": "apartment"},  # MySQL would accept it in a plain IN check
        {"description": "x" * (DESCRIPTION_MAX_LENGTH + 1)},
    ],
)
def test_db_constraints_reject_invalid_values(lessor, fields):
    data = {
        "title": "t",
        "description": "d",
        "price": Decimal("50"),
        "rooms": 1,
        "property_type": "APARTMENT",
        **fields,
    }
    with pytest.raises(IntegrityError), transaction.atomic():
        Listing.objects.create(owner=lessor, **data)


@pytest.mark.parametrize("postal_code", ["1011", "101155", "ABCDE", "10 15"])
def test_invalid_postal_code_fails_validation(listing_factory, postal_code):
    address = listing_factory().address
    address.postal_code = postal_code

    with pytest.raises(ValidationError) as exc_info:
        address.full_clean()

    assert "postal_code" in exc_info.value.message_dict


def test_unknown_federal_state_fails_validation(listing_factory):
    address = listing_factory().address
    address.federal_state = "XX"

    with pytest.raises(ValidationError):
        address.full_clean()


@pytest.mark.parametrize("value", ["XX", "by"])
def test_db_rejects_unknown_federal_state(listing_factory, value):
    """update() skips model validation: the CHECK constraint is the last line."""
    address = listing_factory().address

    with pytest.raises(IntegrityError), transaction.atomic():
        Address.objects.filter(pk=address.pk).update(federal_state=value)


def test_description_length_limit_in_validation(listing_factory):
    listing = listing_factory()
    listing.description = "x" * DESCRIPTION_MAX_LENGTH
    listing.full_clean()

    listing.description += "x"
    with pytest.raises(ValidationError) as exc_info:
        listing.full_clean()

    assert "description" in exc_info.value.message_dict


def test_deleting_listing_deletes_its_address(listing_factory):
    listing = listing_factory()

    listing.delete()

    assert not Address.objects.exists()


def test_owner_with_listings_cannot_be_deleted(listing_factory):
    listing = listing_factory()

    with pytest.raises(ProtectedError):
        listing.owner.delete()


def test_listing_can_have_only_one_address(listing_factory):
    listing = listing_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Address.objects.create(
            listing=listing,
            federal_state=FederalState.BERLIN,
            city="Berlin",
            street="Other 1",
            postal_code="10115",
        )
