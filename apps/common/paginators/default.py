from collections.abc import Sequence
from typing import Any

from django.db.models import QuerySet
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.views import APIView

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


def paginated_response(
    request: Request,
    queryset: QuerySet | Sequence[Any],
    serializer_class: type[BaseSerializer],
    view: APIView | None = None,
    pagination_class: type[DefaultPagination] = DefaultPagination,
) -> Response:
    """Paginate `queryset`, serialize the page and return the standard list response.

    `pagination_class` lets a module use its own page sizes (e.g. ListingPagination).
    """
    paginator = pagination_class()
    page = paginator.paginate_queryset(queryset, request, view=view)
    data = serializer_class(page, many=True, context={"request": request}).data
    return paginator.get_paginated_response(data)
