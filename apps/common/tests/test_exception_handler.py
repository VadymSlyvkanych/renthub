import pytest
from django.http import Http404
from rest_framework import serializers, status
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from apps.common.constants import error_codes
from apps.common.errors import AppError, ConflictError, NotFoundError

factory = APIRequestFactory()


class DateIsOccupiedError(ConflictError):
    code = "DATE_IS_OCCUPIED"
    default_detail = "Dates are already booked."


class _PayloadSerializer(serializers.Serializer):
    price = serializers.IntegerField(min_value=1)


def _call(exc_factory):
    class RaisingView(APIView):
        authentication_classes: list = []
        permission_classes: list = []

        def get(self, request):
            raise exc_factory()

    return RaisingView.as_view()(factory.get("/"))


def _validation_error():
    serializer = _PayloadSerializer(data={"price": 0})
    serializer.is_valid(raise_exception=True)


@pytest.mark.parametrize(
    ("exc_factory", "expected_status", "expected_code"),
    [
        (DateIsOccupiedError, status.HTTP_409_CONFLICT, "DATE_IS_OCCUPIED"),
        (NotFoundError, status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND),
        (AppError, status.HTTP_400_BAD_REQUEST, error_codes.APP_ERROR),
        (Http404, status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND),
        (NotAuthenticated, status.HTTP_403_FORBIDDEN, error_codes.NOT_AUTHENTICATED),
        (PermissionDenied, status.HTTP_403_FORBIDDEN, error_codes.PERMISSION_DENIED),
    ],
)
def test_errors_are_rendered_in_unified_format(exc_factory, expected_status, expected_code):
    response = _call(exc_factory)

    assert response.status_code == expected_status
    assert response.data["error"] == expected_code
    assert set(response.data) == {"error", "detail"}


def test_app_error_uses_default_detail_and_accepts_custom_one():
    assert _call(DateIsOccupiedError).data["detail"] == "Dates are already booked."
    assert _call(lambda: DateIsOccupiedError("2026-12-01 is taken")).data["detail"] == (
        "2026-12-01 is taken"
    )


def test_permission_denied_keeps_custom_code():
    response = _call(lambda: PermissionDenied("Only lessors.", code="not_lessor"))

    assert response.data == {"error": "NOT_LESSOR", "detail": "Only lessors."}


def test_validation_error_returns_field_errors():
    response = _call(lambda: _validation_error())

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == error_codes.VALIDATION_ERROR
    assert "price" in response.data["detail"]


def test_unexpected_exception_becomes_internal_error():
    response = _call(lambda: RuntimeError("boom"))

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.data["error"] == error_codes.INTERNAL_ERROR
    assert "boom" not in str(response.data)


class _ProtectedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response()


def test_jwt_protected_view_returns_401_with_auth_header():
    response = _ProtectedView.as_view()(factory.get("/"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == error_codes.NOT_AUTHENTICATED
    assert response.has_header("WWW-Authenticate")


def test_invalid_jwt_returns_401():
    response = _ProtectedView.as_view()(factory.get("/", HTTP_AUTHORIZATION="Bearer broken"))

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == "TOKEN_NOT_VALID"
