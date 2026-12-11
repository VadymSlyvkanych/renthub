from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.openapi import error_responses
from apps.users.constants.auth import AUTH_THROTTLE_SCOPE
from apps.users.serializers import RegisterSerializer, UserSerializer
from apps.users.services import UserService


class RegisterController(APIView):
    """POST /api/v1/auth/register/"""

    # Registration is public; a stale token in the header must not cause 401.
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = AUTH_THROTTLE_SCOPE

    @extend_schema(
        tags=["auth"],
        summary="Register (gets both roles: RENTER and LESSOR)",
        description=(
            "Email and password; the username is optional (made from the email if empty). The new "
            "user gets both roles."
        ),
        request=RegisterSerializer,
        responses={201: UserSerializer, **error_responses(400, 429)},
        auth=[],
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = UserService().register(serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
