from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.openapi import paginated
from apps.common.paginators import paginated_response
from apps.listings.constants.filter_constants import ORDER_VIEWS_DESC, ORDERING
from apps.listings.paginators import LISTING_PAGINATION_PARAMETERS, ListingPagination
from apps.listings.serializers import ListingSerializer
from apps.listings.services import ListingService


class PopularListingsController(APIView):
    """GET /api/v1/analytics/popular-listings/ - active listings, most viewed first.

    Same as GET /listings/?ordering=-views_count; reuses the listing service.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["analytics"],
        summary="Most viewed active listings",
        description=(
            "Public. Active listings, most viewed first (same as `GET "
            "/listings/?ordering=-views_count`)."
        ),
        parameters=LISTING_PAGINATION_PARAMETERS,
        responses={200: paginated(ListingSerializer)},
        auth=[],
    )
    def get(self, request: Request) -> Response:
        listings = ListingService().list_public({ORDERING: ORDER_VIEWS_DESC})
        return paginated_response(
            request, listings, ListingSerializer, view=self, pagination_class=ListingPagination
        )
