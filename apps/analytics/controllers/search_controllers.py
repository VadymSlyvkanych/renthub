from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.serializers import PopularSearchSerializer, SearchQuerySerializer
from apps.analytics.services import SearchHistoryService
from apps.common.openapi import PAGINATION_PARAMETERS, error_responses, paginated
from apps.common.paginators import paginated_response


class PopularSearchesController(APIView):
    """GET /api/v1/analytics/popular-searches/ - search phrases, most frequent first"""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["analytics"],
        summary="Most frequent search phrases",
        description="Public. Search phrases typed into the listing search, most frequent first.",
        parameters=PAGINATION_PARAMETERS,
        responses={200: paginated(PopularSearchSerializer)},
        auth=[],
    )
    def get(self, request: Request) -> Response:
        searches = SearchHistoryService().popular()
        return paginated_response(request, searches, PopularSearchSerializer, view=self)


class MySearchesController(APIView):
    """GET /api/v1/analytics/my-searches/ - own search history, newest first"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["analytics"],
        summary="My search history, newest first",
        description="Own search history: phrases from the listing search, newest first.",
        parameters=PAGINATION_PARAMETERS,
        responses={200: paginated(SearchQuerySerializer), **error_responses(401)},
    )
    def get(self, request: Request) -> Response:
        searches = SearchHistoryService().history_of(request.user)
        return paginated_response(request, searches, SearchQuerySerializer, view=self)
