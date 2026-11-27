"""Django-level error handlers (outside DRF views), JSON for API paths."""

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.defaults import page_not_found, server_error

from apps.common.constants import error_codes

API_PREFIX = "/api/"


def not_found(request: HttpRequest, exception: Exception) -> HttpResponse:
    """Unknown URL. API clients get the unified JSON error; admin keeps HTML."""
    if request.path.startswith(API_PREFIX):
        return JsonResponse(
            {"error": error_codes.NOT_FOUND, "detail": "Endpoint not found."}, status=404
        )
    return page_not_found(request, exception)


def internal_error(request: HttpRequest) -> HttpResponse:
    if request.path.startswith(API_PREFIX):
        return JsonResponse(
            {"error": error_codes.INTERNAL_ERROR, "detail": "Internal server error."}, status=500
        )
    return server_error(request)
