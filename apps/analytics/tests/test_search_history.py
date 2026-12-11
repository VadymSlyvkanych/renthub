import pytest
from django.urls import reverse
from rest_framework import status as http

from apps.analytics.models import SearchQuery
from apps.analytics.services import SearchHistoryService

pytestmark = pytest.mark.django_db

LIST_URL = reverse("listings:list")
POPULAR_URL = reverse("analytics:popular-searches")
MY_URL = reverse("analytics:my-searches")


def _queries():
    return list(SearchQuery.objects.order_by("id").values_list("query", flat=True))


# ---------- recording ----------


def test_anonymous_search_is_recorded(api_client, listing_factory):
    listing_factory(title="Balcony flat")

    api_client.get(LIST_URL, {"search": "balcony"})

    search = SearchQuery.objects.get()
    assert search.query == "balcony"
    assert search.user is None


def test_search_is_recorded_with_user(renter, auth_client_factory):
    auth_client_factory(renter).get(LIST_URL, {"search": "garden"})

    assert SearchQuery.objects.get().user == renter


def test_search_phrase_is_normalized(api_client):
    api_client.get(LIST_URL, {"search": "  Balcony   BERLIN "})

    assert _queries() == ["balcony berlin"]


def test_search_without_results_is_recorded(api_client):
    response = api_client.get(LIST_URL, {"search": "castle"})

    assert response.data["count"] == 0
    assert _queries() == ["castle"]


@pytest.mark.parametrize("query", [{}, {"search": ""}, {"search": "   "}, {"location": "Berlin"}])
def test_requests_without_keywords_are_not_recorded(api_client, query):
    api_client.get(LIST_URL, query)

    assert not SearchQuery.objects.exists()


def test_only_first_page_is_recorded(api_client, listing_factory, lessor):
    for _ in range(3):
        listing_factory(owner=lessor, title="Balcony flat")

    api_client.get(LIST_URL, {"search": "balcony", "page_size": 1})
    api_client.get(LIST_URL, {"search": "balcony", "page_size": 1, "page": 2})
    api_client.get(LIST_URL, {"search": "balcony", "page_size": 1, "page": 3})
    api_client.get(LIST_URL, {"search": "balcony", "page_size": 1, "page": 1})

    assert _queries() == ["balcony", "balcony"]  # page omitted + explicit page=1


def test_invalid_request_is_not_recorded(api_client):
    response = api_client.get(LIST_URL, {"search": "balcony", "price_min": "abc"})

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert not SearchQuery.objects.exists()


def test_deleting_user_keeps_search_as_anonymous(renter, auth_client_factory):
    auth_client_factory(renter).get(LIST_URL, {"search": "garden"})

    renter.delete()

    assert SearchQuery.objects.get().user is None


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        ("Balcony", "balcony"),
        ("  a   b  ", "a b"),
        ("MÜNCHEN Zentrum", "münchen zentrum"),
        ("  ", ""),
    ],
)
def test_normalize(raw, normalized):
    assert SearchHistoryService.normalize(raw) == normalized


# ---------- popular searches ----------


def _search(client, phrase, times=1):
    for _ in range(times):
        client.get(LIST_URL, {"search": phrase})


def test_popular_searches_most_frequent_first(api_client):
    _search(api_client, "berlin", 3)
    _search(api_client, "Balcony", 2)
    _search(api_client, "balcony ")  # same phrase after normalization
    _search(api_client, "garden", 1)
    _search(api_client, "altbau", 1)

    response = api_client.get(POPULAR_URL)

    assert response.status_code == http.HTTP_200_OK
    assert response.data["results"] == [
        {"query": "balcony", "count": 3},
        {"query": "berlin", "count": 3},  # equal counts: alphabetical
        {"query": "altbau", "count": 1},
        {"query": "garden", "count": 1},
    ]


def test_popular_searches_count_all_users(api_client, renter, auth_client_factory):
    _search(api_client, "loft")
    _search(auth_client_factory(renter), "loft")

    assert api_client.get(POPULAR_URL).data["results"] == [{"query": "loft", "count": 2}]


def test_popular_searches_are_paginated(api_client):
    for phrase in ("a1", "b2", "c3"):
        _search(api_client, phrase)

    response = api_client.get(POPULAR_URL, {"page_size": 2})

    assert response.data["count"] == 3
    assert len(response.data["results"]) == 2


def test_popular_searches_query_count(api_client, django_assert_num_queries):
    for phrase in ("a", "b", "c"):
        _search(api_client, phrase, 2)

    with django_assert_num_queries(2):
        api_client.get(POPULAR_URL)


# ---------- my searches ----------


def test_my_searches_newest_first_only_mine(renter, user_factory, auth_client_factory):
    mine = auth_client_factory(renter)
    _search(mine, "first")
    _search(auth_client_factory(user_factory(roles=["RENTER"])), "not mine")
    _search(mine, "second")

    response = mine.get(MY_URL)

    assert [item["query"] for item in response.data["results"]] == ["second", "first"]
    assert set(response.data["results"][0]) == {"id", "query", "created_at"}


def test_my_searches_require_auth(api_client):
    assert api_client.get(MY_URL).status_code == http.HTTP_401_UNAUTHORIZED


def test_phrase_longer_after_lowercasing_still_fits(api_client):
    """ "İ".lower() is 2 characters: 100 of them become 200. The query is
    valid (100 characters), so it must be stored cut to the column size."""
    response = api_client.get(reverse("listings:list"), {"search": "İ" * 100})

    assert response.status_code == 200
    stored = SearchQuery.objects.get().query
    assert len(stored) <= SearchQuery._meta.get_field("query").max_length


def test_search_with_save_search_false_is_not_recorded(api_client):
    response = api_client.get(LIST_URL, {"search": "balcony", "save_search": "false"})

    assert response.status_code == 200
    assert not SearchQuery.objects.exists()


def test_save_search_true_is_recorded(api_client):
    api_client.get(LIST_URL, {"search": "balcony", "save_search": "true"})

    assert _queries() == ["balcony"]
