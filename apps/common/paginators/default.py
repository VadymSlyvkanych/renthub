from rest_framework.pagination import PageNumberPagination

from apps.common.constants.pagination import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    PAGE_QUERY_PARAM,
    PAGE_SIZE_QUERY_PARAM,
)


class DefaultPagination(PageNumberPagination):
    """`?page=<n>&page_size=<n>`; page_size is capped at MAX_PAGE_SIZE."""

    page_query_param = PAGE_QUERY_PARAM
    page_size_query_param = PAGE_SIZE_QUERY_PARAM
    page_size = DEFAULT_PAGE_SIZE
    max_page_size = MAX_PAGE_SIZE
