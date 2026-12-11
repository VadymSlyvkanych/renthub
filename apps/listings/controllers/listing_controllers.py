from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.constants.pagination import PAGE_QUERY_PARAM
from apps.common.openapi import error_responses, paginated
from apps.common.paginators import paginated_response
from apps.common.permissions import HasPermission, IsOwner
from apps.listings.paginators import LISTING_PAGINATION_PARAMETERS, ListingPagination
from apps.listings.serializers import (
    ListingAvailabilitySerializer,
    ListingDetailSerializer,
    ListingFilterSerializer,
    ListingSerializer,
    ListingWriteSerializer,
)
from apps.listings.services import ListingService

CAN_ADD = HasPermission("listings.add_listing")
CAN_CHANGE = HasPermission("listings.change_listing")
CAN_DELETE = HasPermission("listings.delete_listing")


class ListingListCreateController(APIView):
    """GET /api/v1/listings/  - public list of active listings with search/filters/ordering
    POST /api/v1/listings/ - create a listing (Lessor group)"""

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method == "POST":
            return [IsAuthenticated(), CAN_ADD()]
        return [AllowAny()]

    @extend_schema(
        tags=["listings"],
        operation_id="listings_list",
        summary="Search active listings (filters, ordering, pagination)",
        description=(
            "Public. Only active listings. `search` looks for every word in the title, "
            "description, city, district and federal state name; filters and ordering can be "
            "combined. The phrase is saved to the search history on the first page, unless "
            "`save_search=false`."
        ),
        parameters=[ListingFilterSerializer, *LISTING_PAGINATION_PARAMETERS],
        responses={200: paginated(ListingSerializer), **error_responses(400)},
        auth=[],
    )
    def get(self, request: Request) -> Response:
        filters = ListingFilterSerializer.from_query_params(request.query_params)
        filters.is_valid(raise_exception=True)
        listings = ListingService().search_public(
            filters.validated_data,
            request.user,
            is_first_page=request.query_params.get(PAGE_QUERY_PARAM, "1") == "1",
        )
        return paginated_response(
            request, listings, ListingSerializer, view=self, pagination_class=ListingPagination
        )

    @extend_schema(
        tags=["listings"],
        summary="Create a listing (Lessor)",
        description=(
            "Needs the Lessor role (permission `listings.add_listing`). The address is created "
            "together with the listing."
        ),
        request=ListingWriteSerializer,
        responses={201: ListingDetailSerializer, **error_responses(400, 401, 403)},
    )
    def post(self, request: Request) -> Response:
        serializer = ListingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = ListingService().create(request.user, serializer.validated_data)
        return Response(ListingDetailSerializer(listing).data, status=status.HTTP_201_CREATED)


class ListingDetailController(APIView):
    """GET    /api/v1/listings/{id}/ - public (inactive: owner only)
    PATCH  /api/v1/listings/{id}/ - partial update, owner only
    DELETE /api/v1/listings/{id}/ - delete, owner only"""

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method == "PATCH":
            return [IsAuthenticated(), CAN_CHANGE(), IsOwner()]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), CAN_DELETE(), IsOwner()]
        return [AllowAny()]

    def _get_listing(self, request: Request, pk: int):
        listing = ListingService().get_visible(pk, request.user)
        self.check_object_permissions(request, listing)  # IsOwner for PATCH/DELETE
        return listing

    @extend_schema(
        tags=["listings"],
        operation_id="listings_detail",
        summary="Listing details (records a view)",
        description=(
            "Public. A hidden listing is visible to its owner only (others get 404). Every view "
            "is counted, except the owner's."
        ),
        responses={200: ListingDetailSerializer, **error_responses(404)},
        auth=[],
    )
    def get(self, request: Request, pk: int) -> Response:
        listing = ListingService().view(pk, request.user)
        return Response(ListingDetailSerializer(listing).data)

    @extend_schema(
        tags=["listings"],
        summary="Partially update own listing",
        description=(
            "Address, property type and rooms can't be changed once the listing has "
            "bookings or reviews (409 LISTING_FIELDS_LOCKED)."
        ),
        request=ListingWriteSerializer,
        responses={200: ListingDetailSerializer, **error_responses(400, 401, 403, 404, 409)},
    )
    def patch(self, request: Request, pk: int) -> Response:
        listing = self._get_listing(request, pk)
        serializer = ListingWriteSerializer(listing, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        listing = ListingService().update(listing, serializer.validated_data)
        return Response(ListingDetailSerializer(listing).data)

    @extend_schema(
        tags=["listings"],
        summary="Delete own listing (only if it was never booked)",
        description=(
            "Owner only. A listing with bookings can't be deleted (409 LISTING_HAS_RESERVATIONS): "
            "hide it instead."
        ),
        responses={204: None, **error_responses(401, 403, 404, 409)},
    )
    def delete(self, request: Request, pk: int) -> Response:
        ListingService().delete(self._get_listing(request, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListingAvailabilityController(APIView):
    """PATCH /api/v1/listings/{id}/availability/ - {"is_active": bool}, owner only"""

    permission_classes = [IsAuthenticated, CAN_CHANGE, IsOwner]

    @extend_schema(
        tags=["listings"],
        summary="Show or hide own listing",
        description=(
            'Owner only. Body: `{"is_active": true|false}`. Hidden listings do not appear in '
            "the search."
        ),
        request=ListingAvailabilitySerializer,
        responses={200: ListingDetailSerializer, **error_responses(400, 401, 403, 404)},
    )
    def patch(self, request: Request, pk: int) -> Response:
        service = ListingService()
        listing = service.get_visible(pk, request.user)
        self.check_object_permissions(request, listing)
        serializer = ListingAvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = service.set_availability(listing, serializer.validated_data["is_active"])
        return Response(ListingDetailSerializer(listing).data)


class MyListingsController(APIView):
    """GET /api/v1/listings/my/ - current user's listings, including inactive ones"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["listings"],
        summary="My listings, including hidden ones",
        description="Listings of the current user, including hidden ones.",
        parameters=LISTING_PAGINATION_PARAMETERS,
        responses={200: paginated(ListingSerializer), **error_responses(401)},
    )
    def get(self, request: Request) -> Response:
        listings = ListingService().list_for_owner(request.user)
        return paginated_response(
            request, listings, ListingSerializer, view=self, pagination_class=ListingPagination
        )
