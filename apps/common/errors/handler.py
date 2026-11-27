import logging
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.common.constants import error_codes
from apps.common.errors.base import AppError

logger = logging.getLogger(__name__)


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Render every API error as `{"error": "<CODE>", "detail": ...}`."""
    if isinstance(exc, AppError):
        return Response({"error": exc.code, "detail": exc.detail}, status=exc.status_code)

    response = drf_exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        return Response(
            {"error": error_codes.INTERNAL_ERROR, "detail": "Internal server error."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, ValidationError):
        detail = response.data
    elif isinstance(response.data, dict) and "detail" in response.data:
        detail = response.data["detail"]
    else:
        detail = response.data

    response.data = {"error": _resolve_code(exc), "detail": detail}
    return response


def _resolve_code(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return error_codes.VALIDATION_ERROR
    if isinstance(exc, Http404):
        return error_codes.NOT_FOUND
    if isinstance(exc, DjangoPermissionDenied):
        return error_codes.PERMISSION_DENIED
    if isinstance(exc, APIException):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else exc.default_code
        return str(code).upper()
    return error_codes.APP_ERROR
