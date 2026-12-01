"""Helpers for describing our APIView controllers in the OpenAPI schema (Swagger)."""

from functools import cache

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, inline_serializer
from rest_framework import serializers

from apps.common.constants.pagination import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    PAGE_QUERY_PARAM,
    PAGE_SIZE_QUERY_PARAM,
)


class ErrorSerializer(serializers.Serializer):
    """Unified error body produced by apps.common.errors.handler."""

    error = serializers.CharField(help_text="Machine-readable code, e.g. DATE_IS_OCCUPIED")
    detail = serializers.JSONField(help_text="Message, or field errors for VALIDATION_ERROR")


_ERROR_DESCRIPTIONS = {
    400: "Validation or business-rule error",
    401: "Missing or invalid token",
    403: "Not allowed",
    404: "Not found",
    409: "Conflict with the current state",
    429: "Too many requests",
}


def error_responses(*status_codes: int) -> dict[int, OpenApiResponse]:
    return {
        code: OpenApiResponse(ErrorSerializer, description=_ERROR_DESCRIPTIONS[code])
        for code in status_codes
    }


@cache  # one component per item serializer, reused by every list endpoint
def paginated(serializer_class: type[serializers.Serializer]) -> serializers.Serializer:
    """Schema of DefaultPagination's response wrapping `serializer_class` items."""
    return inline_serializer(
        name=f"Paginated{serializer_class.__name__.removesuffix('Serializer')}List",
        fields={
            "count": serializers.IntegerField(),
            "next": serializers.URLField(allow_null=True),
            "previous": serializers.URLField(allow_null=True),
            "results": serializer_class(many=True),
        },
    )


def pagination_parameters(default_size: int, max_size: int) -> list[OpenApiParameter]:
    """?page and ?page_size query parameters, described with the actual page sizes."""
    return [
        OpenApiParameter(PAGE_QUERY_PARAM, OpenApiTypes.INT, description="Page number (from 1)"),
        OpenApiParameter(
            PAGE_SIZE_QUERY_PARAM,
            OpenApiTypes.INT,
            description=f"Items per page (default {default_size}, max {max_size})",
        ),
    ]


PAGINATION_PARAMETERS = pagination_parameters(DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE)
