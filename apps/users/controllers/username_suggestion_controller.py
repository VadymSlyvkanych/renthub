from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.openapi import error_responses
from apps.users.constants.auth import USERNAME_SUGGESTION_THROTTLE_SCOPE
from apps.users.serializers import UsernameSuggestionQuerySerializer, UsernameSuggestionSerializer
from apps.users.services import UserService


class UsernameSuggestionController(APIView):
    """GET /api/v1/auth/username-suggestion/?email=... -> {"username": "anna2"}"""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    # Rate-limited: otherwise taken usernames could be probed quickly.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = USERNAME_SUGGESTION_THROTTLE_SCOPE

    @extend_schema(
        tags=["auth"],
        summary="Suggest a free username for an email (registration form)",
        description=(
            "The part of the email before @, with a number added if taken. Only a "
            "suggestion: nothing is reserved, registration checks the username again."
        ),
        parameters=[UsernameSuggestionQuerySerializer],
        responses={200: UsernameSuggestionSerializer, **error_responses(400, 429)},
        auth=[],
    )
    def get(self, request: Request) -> Response:
        query = UsernameSuggestionQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        username = UserService().suggest_username(query.validated_data["email"])
        return Response(UsernameSuggestionSerializer({"username": username}).data)
