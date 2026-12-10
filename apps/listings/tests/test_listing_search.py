from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from apps.common.constants import error_codes
from apps.listings.choices import FederalState, PropertyType
from apps.listings.models import Listing

pytestmark = pytest.mark.django_db

URL = reverse("listings:list")


@pytest.fixture
def catalog(listing_factory, lessor):
    """Five active listings + one hidden, with distinct attributes."""

    def make(key, **fields):
        return key, listing_factory(owner=lessor, **fields)

    items = dict(
        [
            make(
                "berlin_loft",
                title="Sunny loft",
                description="Big balcony, quiet street",
                price=Decimal("120.00"),
                rooms=3,
                property_type=PropertyType.APARTMENT,
                address={"city": "Berlin", "district": "Kreuzberg", "federal_state": "BE"},
            ),
            make(
                "munich_house",
                title="Family house",
                description="Garden and garage",
                price=Decimal("250.00"),
                rooms=5,
                property_type=PropertyType.HOUSE,
                address={"city": "München", "district": "Schwabing", "federal_state": "BY"},
            ),
            make(
                "hamburg_studio",
                title="Cosy studio",
                description="Near the harbour, with balcony",
                price=Decimal("60.00"),
                rooms=1,
                property_type=PropertyType.STUDIO,
                address={"city": "Hamburg", "district": "Altona", "federal_state": "HH"},
            ),
            make(
                "cologne_room",
                title="Room in shared flat",
                description="Students welcome",
                price=Decimal("35.00"),
                rooms=1,
                property_type=PropertyType.ROOM,
                address={"city": "Köln", "district": "Ehrenfeld", "federal_state": "NW"},
            ),
            make(
                "nuremberg_flat",
                title="Modern apartment",
                description="Balcony with a view of the old town",
                price=Decimal("90.00"),
                rooms=2,
                property_type=PropertyType.APARTMENT,
                address={"city": "Nürnberg", "district": "Altstadt", "federal_state": "BY"},
            ),
            make(
                "hidden",
                title="Hidden balcony flat",
                description="Not visible",
                price=Decimal("100.00"),
                rooms=2,
                is_active=False,
            ),
        ]
    )
    # Distinct creation times: oldest first in the dict order.
    base = timezone.now() - timedelta(days=10)
    for offset, listing in enumerate(items.values()):
        Listing.objects.filter(pk=listing.pk).update(created_at=base + timedelta(days=offset))
    return items


def _ids(response):
    assert response.status_code == status.HTTP_200_OK, response.data
    return [item["id"] for item in response.data["results"]]


def _keys(catalog, response):
    by_id = {listing.id: key for key, listing in catalog.items()}
    return {by_id[pk] for pk in _ids(response)}


# ---------- search ----------


def test_search_in_title_and_description(api_client, catalog):
    response = api_client.get(URL, {"search": "balcony"})

    # title or description; hidden listing is never returned
    assert _keys(catalog, response) == {"berlin_loft", "hamburg_studio", "nuremberg_flat"}


def test_search_is_case_insensitive(api_client, catalog):
    assert _keys(catalog, api_client.get(URL, {"search": "GARDEN"})) == {"munich_house"}


def test_search_requires_all_words(api_client, catalog):
    response = api_client.get(URL, {"search": "balcony harbour"})

    assert _keys(catalog, response) == {"hamburg_studio"}


def test_blank_search_returns_everything_active(api_client, catalog):
    assert len(_ids(api_client.get(URL, {"search": "   "}))) == 5


def test_search_without_matches(api_client, catalog):
    assert _ids(api_client.get(URL, {"search": "castle"})) == []


# ---------- one search box: words and places ----------


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("berlin", {"berlin_loft"}),  # city
        ("schwabing", {"munich_house"}),  # district
        ("Bayern", {"munich_house", "nuremberg_flat"}),  # federal state name
        ("balcony bayern", {"nuremberg_flat"}),  # a word and a place together
        ("balcony altona", {"hamburg_studio"}),
        ("garden berlin", set()),  # every word must match
    ],
)
def test_search_also_finds_places(api_client, catalog, search, expected):
    assert _keys(catalog, api_client.get(URL, {"search": search})) == expected


def test_search_ignores_state_codes(api_client, catalog):
    """ "by" is an ordinary word, not Bayern: codes are for federal_state."""
    assert _keys(catalog, api_client.get(URL, {"search": "by"})) == set()


def test_short_words_are_not_matched_with_state_names(api_client, listing_factory):
    """ "an" is inside "Brandenburg": too short to count as a place."""
    lake = listing_factory(
        title="Lake house",
        description="Quiet",
        address={"city": "Potsdam", "district": "", "federal_state": "BB"},
    )

    assert lake.id not in _ids(api_client.get(URL, {"search": "an"}))
    assert lake.id in _ids(api_client.get(URL, {"search": "brandenburg"}))


# ---------- federal_state filter ----------


def test_federal_state_filter(api_client, catalog):
    response = api_client.get(URL, {"federal_state": "BY"})

    assert _keys(catalog, response) == {"munich_house", "nuremberg_flat"}


def test_several_federal_states(api_client, catalog):
    response = api_client.get(URL, {"federal_state": "BE,HH"})

    assert _keys(catalog, response) == {"berlin_loft", "hamburg_studio"}


def test_unknown_federal_state_is_400(api_client, catalog):
    response = api_client.get(URL, {"federal_state": "XX"})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "federal_state" in response.data["detail"]


# ---------- price & rooms ----------


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"price_min": "90"}, {"berlin_loft", "munich_house", "nuremberg_flat"}),
        ({"price_max": "60"}, {"hamburg_studio", "cologne_room"}),
        (
            {"price_min": "60", "price_max": "120"},
            {"berlin_loft", "hamburg_studio", "nuremberg_flat"},
        ),
        ({"price_min": "90.00", "price_max": "90.00"}, {"nuremberg_flat"}),
    ],
)
def test_price_range(api_client, catalog, query, expected):
    assert _keys(catalog, api_client.get(URL, query)) == expected


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"rooms_min": "3"}, {"berlin_loft", "munich_house"}),
        ({"rooms_max": "1"}, {"hamburg_studio", "cologne_room"}),
        ({"rooms_min": "2", "rooms_max": "3"}, {"berlin_loft", "nuremberg_flat"}),
    ],
)
def test_rooms_range(api_client, catalog, query, expected):
    assert _keys(catalog, api_client.get(URL, query)) == expected


# ---------- location ----------


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("berlin", {"berlin_loft"}),  # city, case-insensitive
        ("Altona", {"hamburg_studio"}),  # district
        ("Bayern", {"munich_house", "nuremberg_flat"}),  # federal state name
        ("bay", {"munich_house", "nuremberg_flat"}),  # part of the state name
        ("BY", {"munich_house", "nuremberg_flat"}),  # federal state code
        ("nw", {"cologne_room"}),  # code, any case
        ("München", {"munich_house"}),  # non-ASCII city
        ("Hamburg", {"hamburg_studio"}),  # city and state have the same name
        ("Paris", set()),
    ],
)
def test_location(api_client, catalog, location, expected):
    assert _keys(catalog, api_client.get(URL, {"location": location})) == expected


# ---------- property type ----------


def test_single_property_type(api_client, catalog):
    response = api_client.get(URL, {"property_type": "APARTMENT"})

    assert _keys(catalog, response) == {"berlin_loft", "nuremberg_flat"}


def test_property_types_as_repeated_params(api_client, catalog):
    response = api_client.get(f"{URL}?property_type=HOUSE&property_type=STUDIO")

    assert _keys(catalog, response) == {"munich_house", "hamburg_studio"}


def test_property_types_comma_separated(api_client, catalog):
    response = api_client.get(URL, {"property_type": "HOUSE, ROOM"})

    assert _keys(catalog, response) == {"munich_house", "cologne_room"}


# ---------- ordering ----------


@pytest.mark.parametrize(
    ("ordering", "expected"),
    [
        (
            "price",
            ["cologne_room", "hamburg_studio", "nuremberg_flat", "berlin_loft", "munich_house"],
        ),
        (
            "-price",
            ["munich_house", "berlin_loft", "nuremberg_flat", "hamburg_studio", "cologne_room"],
        ),
        (
            "created_at",
            ["berlin_loft", "munich_house", "hamburg_studio", "cologne_room", "nuremberg_flat"],
        ),
        (
            "-created_at",
            ["nuremberg_flat", "cologne_room", "hamburg_studio", "munich_house", "berlin_loft"],
        ),
    ],
)
def test_ordering(api_client, catalog, ordering, expected):
    response = api_client.get(URL, {"ordering": ordering})

    assert _ids(response) == [catalog[key].id for key in expected]


def test_default_ordering_is_newest_first(api_client, catalog):
    assert _ids(api_client.get(URL)) == _ids(api_client.get(URL, {"ordering": "-created_at"}))


def test_equal_prices_have_stable_order(api_client, listing_factory, lessor):
    same_price = [listing_factory(owner=lessor, price=Decimal("50")) for _ in range(4)]

    first_page = _ids(api_client.get(URL, {"ordering": "price", "page_size": 2}))
    second_page = _ids(api_client.get(URL, {"ordering": "price", "page_size": 2, "page": 2}))

    assert sorted(first_page + second_page) == sorted(listing.id for listing in same_price)


# ---------- combinations ----------


def test_combined_filters(api_client, catalog):
    response = api_client.get(
        URL,
        {
            "search": "balcony",
            "location": "Bayern",
            "price_max": "100",
            "rooms_min": "2",
            "property_type": "APARTMENT",
        },
    )

    assert _keys(catalog, response) == {"nuremberg_flat"}


def test_filters_with_ordering_and_pagination(api_client, catalog):
    response = api_client.get(
        URL, {"search": "balcony", "ordering": "price", "page_size": 2, "page": 1}
    )

    assert response.data["count"] == 3
    assert _ids(response) == [catalog["hamburg_studio"].id, catalog["nuremberg_flat"].id]


def test_unknown_params_are_ignored(api_client, catalog):
    assert len(_ids(api_client.get(URL, {"color": "blue"}))) == 5


def test_query_count_with_all_filters(api_client, catalog, django_assert_num_queries):
    # INSERT into search history + COUNT + SELECT, however many filters are applied
    with django_assert_num_queries(3):
        response = api_client.get(
            URL,
            {
                "search": "balcony",
                "location": "Bayern",
                "price_min": "10",
                "rooms_max": "4",
                "property_type": "APARTMENT,STUDIO",
                "ordering": "-price",
            },
        )

    assert _keys(catalog, response) == {"nuremberg_flat"}


# ---------- validation ----------


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ({"price_min": "abc"}, "price_min"),
        ({"price_min": "-1"}, "price_min"),
        ({"price_min": "200", "price_max": "100"}, "price_min"),
        ({"rooms_min": "two"}, "rooms_min"),
        ({"rooms_min": "0"}, "rooms_min"),
        ({"rooms_min": "4", "rooms_max": "2"}, "rooms_min"),
        ({"property_type": "CASTLE"}, "property_type"),
        ({"property_type": "HOUSE,CASTLE"}, "property_type"),
        ({"ordering": "title"}, "ordering"),
        ({"search": "x" * 101}, "search"),
    ],
)
def test_invalid_params_return_400(api_client, catalog, query, field):
    response = api_client.get(URL, query)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == error_codes.VALIDATION_ERROR
    assert field in response.data["detail"]


def test_federal_state_codes_cover_all_states():
    assert len(FederalState.choices) == 16
