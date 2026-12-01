import pytest
from django.urls import reverse

from apps.analytics.models import SearchQuery
from apps.common.paginators import DefaultPagination
from apps.listings.constants.pagination_constants import LISTING_MAX_PAGE_SIZE, LISTING_PAGE_SIZE
from apps.listings.paginators import ListingPagination

pytestmark = pytest.mark.django_db


def test_listing_pagination_extends_the_common_one():
    assert issubclass(ListingPagination, DefaultPagination)
    assert (ListingPagination.page_size, ListingPagination.max_page_size) == (12, 48)
    assert ListingPagination.page_size_query_param == DefaultPagination.page_size_query_param


@pytest.fixture
def fifty_listings(listing_factory, lessor):
    return [listing_factory(owner=lessor) for _ in range(50)]


@pytest.mark.parametrize("url_name", ["listings:list", "listings:my", "analytics:popular-listings"])
def test_listing_lists_use_listing_page_size(url_name, fifty_listings, lessor, auth_client_factory):
    response = auth_client_factory(lessor).get(reverse(url_name))

    assert response.data["count"] == 50
    assert len(response.data["results"]) == LISTING_PAGE_SIZE


def test_listing_page_size_is_capped(api_client, fifty_listings):
    response = api_client.get(reverse("listings:list"), {"page_size": 1000})

    assert len(response.data["results"]) == LISTING_MAX_PAGE_SIZE


def test_other_lists_keep_the_common_page_size(api_client):
    SearchQuery.objects.bulk_create(SearchQuery(query=f"q{i}") for i in range(15))

    response = api_client.get(reverse("analytics:popular-searches"))

    assert len(response.data["results"]) == DefaultPagination.page_size == 10
