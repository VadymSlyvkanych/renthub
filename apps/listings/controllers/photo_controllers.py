from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.openapi import error_responses
from apps.common.permissions import HasPermission, IsOwner
from apps.listings.constants.photo_constants import PHOTO_UPLOAD_THROTTLE_SCOPE
from apps.listings.models import Listing
from apps.listings.serializers import (
    ListingPhotoOrderSerializer,
    ListingPhotoSerializer,
    ListingPhotoUploadSerializer,
)
from apps.listings.services import ListingPhotoService, ListingService

CAN_CHANGE = HasPermission("listings.change_listing")


class _OwnListingPhotosMixin:
    """Photos are managed by the listing owner (same rights as editing it)."""

    permission_classes = [IsAuthenticated, CAN_CHANGE, IsOwner]

    def get_listing(self, request: Request, pk: int) -> Listing:
        listing = ListingService().get_visible(pk, request.user)
        self.check_object_permissions(request, listing)
        return listing


class ListingPhotoUploadController(_OwnListingPhotosMixin, APIView):
    """POST /api/v1/listings/{id}/photos/ - upload a photo (multipart/form-data, field "image")"""

    # The only endpoint that accepts multipart: files can't be sent as JSON.
    parser_classes = [MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = PHOTO_UPLOAD_THROTTLE_SCOPE

    @extend_schema(
        tags=["listings"],
        summary="Upload a photo of own listing",
        description=(
            "multipart/form-data with the file in the `image` field. JPEG, PNG or WebP, "
            "at most 5 MB, at most 10 photos per listing. Stored as JPEG (longer side "
            "≤ 1600 px) without metadata such as GPS position."
        ),
        request={"multipart/form-data": ListingPhotoUploadSerializer},
        responses={201: ListingPhotoSerializer, **error_responses(400, 401, 403, 404, 409)},
    )
    def post(self, request: Request, pk: int) -> Response:
        listing = self.get_listing(request, pk)
        serializer = ListingPhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photo = ListingPhotoService().add(listing, serializer.validated_data["image"])
        return Response(ListingPhotoSerializer(photo).data, status=status.HTTP_201_CREATED)


class ListingPhotoOrderController(_OwnListingPhotosMixin, APIView):
    """PUT /api/v1/listings/{id}/photos/order/ - {"photo_ids": [...]}; the first is the cover"""

    @extend_schema(
        tags=["listings"],
        summary="Reorder photos of own listing",
        description=(
            "Owner only. `photo_ids` lists every photo of the listing exactly once; the first one "
            "becomes the cover."
        ),
        request=ListingPhotoOrderSerializer,
        responses={200: ListingPhotoSerializer(many=True), **error_responses(400, 401, 403, 404)},
    )
    def put(self, request: Request, pk: int) -> Response:
        listing = self.get_listing(request, pk)
        serializer = ListingPhotoOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        photos = ListingPhotoService().reorder(listing, serializer.validated_data["photo_ids"])
        return Response(ListingPhotoSerializer(photos, many=True).data)


class ListingPhotoDetailController(_OwnListingPhotosMixin, APIView):
    """DELETE /api/v1/listings/{id}/photos/{photo_id}/ - delete a photo (and its file)"""

    @extend_schema(
        tags=["listings"],
        summary="Delete a photo of own listing",
        description="Owner only. The file is deleted too.",
        responses={204: None, **error_responses(401, 403, 404)},
    )
    def delete(self, request: Request, pk: int, photo_id: int) -> Response:
        listing = self.get_listing(request, pk)
        ListingPhotoService().delete(listing, photo_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
