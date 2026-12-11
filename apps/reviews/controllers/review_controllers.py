from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.openapi import PAGINATION_PARAMETERS, error_responses, paginated
from apps.common.paginators import paginated_response
from apps.common.permissions import HasPermission
from apps.reviews.serializers import (
    ReviewCreateSerializer,
    ReviewListQuerySerializer,
    ReviewSerializer,
)
from apps.reviews.services import ReviewService


class ReviewListCreateController(APIView):
    """GET  /api/v1/reviews/?listing_id=<id> - reviews of a listing, newest first (public)
    POST /api/v1/reviews/                  - review a finished stay (Renter group)"""

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method == "POST":
            return [IsAuthenticated(), HasPermission("reviews.add_review")()]
        return [AllowAny()]

    @extend_schema(
        tags=["reviews"],
        operation_id="reviews_list",
        summary="Reviews of a listing, newest first",
        description="Public. Reviews of a hidden listing are visible to its owner only.",
        parameters=[ReviewListQuerySerializer, *PAGINATION_PARAMETERS],
        responses={200: paginated(ReviewSerializer), **error_responses(400, 404)},
        auth=[],
    )
    def get(self, request: Request) -> Response:
        query = ReviewListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        reviews = ReviewService().list_for_listing(query.validated_data["listing_id"], request.user)
        return paginated_response(request, reviews, ReviewSerializer, view=self)

    @extend_schema(
        tags=["reviews"],
        summary="Review a finished stay (guest only)",
        description=(
            "Needs the Renter role. Only the guest of a confirmed booking, from the check-out "
            "day, once per booking. The listing is taken from the booking."
        ),
        request=ReviewCreateSerializer,
        responses={201: ReviewSerializer, **error_responses(400, 401, 403, 404)},
    )
    def post(self, request: Request) -> Response:
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = ReviewService().create(request.user, **serializer.validated_data)
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)
