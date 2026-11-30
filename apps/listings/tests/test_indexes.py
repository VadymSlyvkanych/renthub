from apps.listings.models import Address, Listing


def test_every_index_starts_with_is_active():
    """Public queries always filter is_active=True: each index must start with it,
    so the database reads only the active part of the index."""
    indexes = {index.name: index.fields for index in Listing._meta.indexes}

    assert indexes == {
        "listing_active_price_idx": ["is_active", "price"],
        "listing_active_rooms_idx": ["is_active", "rooms"],
        "listing_active_created_idx": ["is_active", "created_at"],
        "listing_active_type_idx": ["is_active", "property_type"],
    }


def test_address_has_no_useless_city_index():
    """City search is icontains (LIKE '%x%'): an index on city would never be used."""
    assert {index.name: index.fields for index in Address._meta.indexes} == {
        "address_state_idx": ["federal_state"],
    }
