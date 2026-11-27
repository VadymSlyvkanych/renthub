import pytest
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.common.constants.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from apps.common.paginators import DefaultPagination

factory = APIRequestFactory()
ITEMS = list(range(1, 101))


def _paginate(query: str = ""):
    paginator = DefaultPagination()
    page = paginator.paginate_queryset(ITEMS, Request(factory.get(f"/{query}")))
    return paginator, page


def test_default_page_size():
    _, page = _paginate()

    assert page == ITEMS[:DEFAULT_PAGE_SIZE]


def test_page_and_page_size_params():
    paginator, page = _paginate("?page=2&page_size=5")

    assert page == [6, 7, 8, 9, 10]
    response = paginator.get_paginated_response(page)
    assert response.data["count"] == len(ITEMS)
    assert set(response.data) == {"count", "next", "previous", "results"}


def test_page_size_is_capped():
    _, page = _paginate("?page_size=1000")

    assert len(page) == MAX_PAGE_SIZE


@pytest.mark.parametrize("page", ["0", "-1", "abc", "999"])
def test_invalid_page_raises_not_found(page):
    with pytest.raises(NotFound):
        _paginate(f"?page={page}")
