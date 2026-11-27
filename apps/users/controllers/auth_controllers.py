from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.users.constants.auth import AUTH_THROTTLE_SCOPE
from apps.users.serializers import (
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    UserSerializer,
)
from apps.users.services import AuthService


class LoginController(APIView):
    """POST /api/v1/auth/login/ -> access + refresh tokens and the user."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = AUTH_THROTTLE_SCOPE

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = AuthService().login(**serializer.validated_data)
        return Response(LoginResponseSerializer(result).data, status=status.HTTP_200_OK)


class RefreshController(TokenRefreshView):
    """POST /api/v1/auth/refresh/ -> new access (and rotated refresh) token.

    SimpleJWT's view is reused as is: it rotates the refresh token and
    blacklists the old one (ROTATE_REFRESH_TOKENS / BLACKLIST_AFTER_ROTATION).
    """


class LogoutController(APIView):
    """POST /api/v1/auth/logout/ -> revoke the given refresh token."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AuthService().logout(request.user, serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeController(APIView):
    """GET /api/v1/auth/me/ -> current user."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)
