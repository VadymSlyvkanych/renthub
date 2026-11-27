from rest_framework import status
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.constants.pagination import PAGE_QUERY_PARAM
from apps.common.paginators import paginated_response
from apps.common.permissions import HasPermission, IsOwner
from apps.listings.serializers import (
    ListingAvailabilitySerializer,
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

    def get(self, request: Request) -> Response:
        filters = ListingFilterSerializer.from_query_params(request.query_params)
        filters.is_valid(raise_exception=True)
        listings = ListingService().search_public(
            filters.validated_data,
            request.user,
            is_first_page=request.query_params.get(PAGE_QUERY_PARAM, "1") == "1",
        )
        return paginated_response(request, listings, ListingSerializer, view=self)

    def post(self, request: Request) -> Response:
        serializer = ListingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = ListingService().create(request.user, serializer.validated_data)
        return Response(ListingSerializer(listing).data, status=status.HTTP_201_CREATED)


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

    def get(self, request: Request, pk: int) -> Response:
        listing = ListingService().view(pk, request.user)
        return Response(ListingSerializer(listing).data)

    def patch(self, request: Request, pk: int) -> Response:
        listing = self._get_listing(request, pk)
        serializer = ListingWriteSerializer(listing, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        listing = ListingService().update(listing, serializer.validated_data)
        return Response(ListingSerializer(listing).data)

    def delete(self, request: Request, pk: int) -> Response:
        ListingService().delete(self._get_listing(request, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListingAvailabilityController(APIView):
    """PATCH /api/v1/listings/{id}/availability/ - {"is_active": bool}, owner only"""

    permission_classes = [IsAuthenticated, CAN_CHANGE, IsOwner]

    def patch(self, request: Request, pk: int) -> Response:
        service = ListingService()
        listing = service.get_visible(pk, request.user)
        self.check_object_permissions(request, listing)
        serializer = ListingAvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = service.set_availability(listing, serializer.validated_data["is_active"])
        return Response(ListingSerializer(listing).data)


class MyListingsController(APIView):
    """GET /api/v1/listings/my/ - current user's listings, including inactive ones"""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        listings = ListingService().list_for_owner(request.user)
        return paginated_response(request, listings, ListingSerializer, view=self)
