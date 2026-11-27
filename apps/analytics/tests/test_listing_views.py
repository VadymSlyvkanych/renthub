import pytest
from django.urls import reverse
from rest_framework import status as http

from apps.analytics.models import ListingView
from apps.reservations.choices import ReservationStatus as S
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db

LIST_URL = reverse("listings:list")
POPULAR_URL = reverse("analytics:popular-listings")


def detail_url(pk: int) -> str:
    return reverse("listings:detail", args=[pk])


def _ids(response):
    assert response.status_code == http.HTTP_200_OK, response.data
    return [item["id"] for item in response.data["results"]]


def _add_views(listing, count, user=None):
    ListingView.objects.bulk_create(ListingView(listing=listing, user=user) for _ in range(count))


def _add_reviews(listing, count, reservation_factory):
    for _ in range(count):
        reservation = reservation_factory(listing=listing, start=-10, nights=1, status=S.CHECKED_IN)
        Review.objects.create(
            reservation=reservation,
            listing=listing,
            user=reservation.user,
            rating=5,
            comment="ok",
        )


# ---------- recording views ----------


def test_anonymous_view_is_recorded(api_client, listing_factory):
    listing = listing_factory()

    api_client.get(detail_url(listing.id))

    view = ListingView.objects.get()
    assert view.listing == listing
    assert view.user is None


def test_authenticated_view_is_recorded_with_user(renter, auth_client_factory, listing_factory):
    listing = listing_factory()

    auth_client_factory(renter).get(detail_url(listing.id))

    assert ListingView.objects.get().user == renter


def test_every_view_is_recorded(api_client, listing_factory):
    listing = listing_factory()

    for _ in range(3):
        api_client.get(detail_url(listing.id))

    assert ListingView.objects.filter(listing=listing).count() == 3


def test_owner_views_are_not_counted(lessor, auth_client_factory, listing_factory):
    listing = listing_factory(owner=lessor)

    auth_client_factory(lessor).get(detail_url(listing.id))

    assert not ListingView.objects.exists()


def test_hidden_or_missing_listing_is_not_recorded(api_client, listing_factory):
    hidden = listing_factory(is_active=False)

    assert api_client.get(detail_url(hidden.id)).status_code == http.HTTP_404_NOT_FOUND
    assert api_client.get(detail_url(999999)).status_code == http.HTTP_404_NOT_FOUND
    assert not ListingView.objects.exists()


def test_list_patch_and_delete_do_not_record_views(lessor, auth_client_factory, listing_factory):
    listing = listing_factory(owner=lessor)
    other = listing_factory()
    client = auth_client_factory(lessor)

    client.get(LIST_URL)
    client.patch(detail_url(listing.id), {"title": "New"})
    client.delete(detail_url(listing.id))

    assert not ListingView.objects.filter(listing=other).exists()
    assert not ListingView.objects.exists()


def test_detail_shows_views_count(api_client, listing_factory):
    listing = listing_factory()
    _add_views(listing, 4)

    response = api_client.get(detail_url(listing.id))

    # Counted before the current view is recorded.
    assert response.data["views_count"] == 4
    assert ListingView.objects.count() == 5


def test_deleting_listing_deletes_its_views(lessor, auth_client_factory, listing_factory):
    listing = listing_factory(owner=lessor)
    _add_views(listing, 2)

    auth_client_factory(lessor).delete(detail_url(listing.id))

    assert not ListingView.objects.exists()


def test_deleting_user_keeps_views_as_anonymous(renter, listing_factory):
    listing = listing_factory()
    _add_views(listing, 1, user=renter)

    renter.delete()

    assert ListingView.objects.get().user is None


# ---------- popularity ordering ----------


@pytest.fixture
def ranked(listing_factory, reservation_factory):
    """three listings: (views, reviews) = a: (5, 0), b: (1, 2), c: (0, 1)"""
    a, b, c = listing_factory(), listing_factory(), listing_factory()
    _add_views(a, 5)
    _add_views(b, 1)
    _add_reviews(b, 2, reservation_factory)
    _add_reviews(c, 1, reservation_factory)
    return a, b, c


def test_order_by_views(api_client, ranked):
    a, b, c = ranked

    assert _ids(api_client.get(LIST_URL, {"ordering": "-views_count"})) == [a.id, b.id, c.id]
    assert _ids(api_client.get(LIST_URL, {"ordering": "views_count"})) == [c.id, b.id, a.id]


def test_order_by_reviews(api_client, ranked):
    a, b, c = ranked

    assert _ids(api_client.get(LIST_URL, {"ordering": "-reviews_count"})) == [b.id, c.id, a.id]
    assert _ids(api_client.get(LIST_URL, {"ordering": "reviews_count"})) == [a.id, c.id, b.id]


def test_counts_are_not_multiplied_by_each_other(api_client, ranked):
    """Reviews and views are counted independently (no JOIN row multiplication)."""
    _, b, _ = ranked

    item = next(i for i in api_client.get(LIST_URL).data["results"] if i["id"] == b.id)

    assert (item["views_count"], item["reviews_count"]) == (1, 2)


def test_popularity_ordering_combines_with_filters(api_client, ranked):
    a, b, c = ranked
    a.price = 500
    a.save()

    response = api_client.get(LIST_URL, {"ordering": "-views_count", "price_max": "100"})

    assert _ids(response) == [b.id, c.id]


def test_list_query_count_with_views_and_reviews(api_client, ranked, django_assert_num_queries):
    with django_assert_num_queries(2):
        api_client.get(LIST_URL, {"ordering": "-views_count"})


# ---------- popular listings endpoint ----------


def test_popular_listings_most_viewed_first(api_client, ranked, listing_factory):
    a, b, c = ranked
    hidden = listing_factory(is_active=False)
    _add_views(hidden, 100)

    response = api_client.get(POPULAR_URL)

    assert _ids(response) == [a.id, b.id, c.id]


def test_popular_listings_are_paginated(api_client, ranked):
    response = api_client.get(POPULAR_URL, {"page_size": 1})

    assert response.data["count"] == 3
    assert len(response.data["results"]) == 1
