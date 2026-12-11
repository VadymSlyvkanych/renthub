from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.common.openapi import error_responses
from apps.users.constants.auth import AUTH_THROTTLE_SCOPE
from apps.users.serializers import (
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    RefreshSerializer,
    UserSerializer,
)
from apps.users.services import AuthService


class LoginController(APIView):
    """POST /api/v1/auth/login/ -> access + refresh tokens and the user."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = AUTH_THROTTLE_SCOPE

    @extend_schema(
        tags=["auth"],
        summary="Log in with email and password",
        description=(
            "`login` is the email or the username. Returns an access token, a refresh token and "
            "the user."
        ),
        request=LoginSerializer,
        responses={200: LoginResponseSerializer, **error_responses(400, 401, 429)},
        auth=[],
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = AuthService().login(**serializer.validated_data)
        return Response(LoginResponseSerializer(result).data, status=status.HTTP_200_OK)


@extend_schema(
    tags=["auth"],
    summary="Get a new access token (rotates the refresh token)",
    description=(
        "Returns a new access token and a new refresh token; the old refresh token is blacklisted."
    ),
)
class RefreshController(TokenRefreshView):
    """POST /api/v1/auth/refresh/ -> new access (and rotated refresh) token.

    SimpleJWT's view: it rotates the refresh token and blacklists the old one
    (ROTATE_REFRESH_TOKENS / BLACKLIST_AFTER_ROTATION). Our serializer turns a
    token of a deleted user into 401 instead of 500.
    """

    serializer_class = RefreshSerializer


class LogoutController(APIView):
    """POST /api/v1/auth/logout/ -> revoke the given refresh token."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["auth"],
        summary="Log out: revoke the refresh token",
        description="The given refresh token is blacklisted and can't be used again.",
        request=LogoutSerializer,
        responses={204: None, **error_responses(400, 401)},
    )
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AuthService().logout(request.user, serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeController(APIView):
    """GET /api/v1/auth/me/ -> current user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["auth"],
        summary="Current user",
        description="The current user with their roles.",
        responses={200: UserSerializer, **error_responses(401)},
    )
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)
