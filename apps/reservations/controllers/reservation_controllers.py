from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.openapi import PAGINATION_PARAMETERS, error_responses, paginated
from apps.common.paginators import paginated_response
from apps.common.permissions import HasPermission, IsLessor
from apps.reservations.serializers import (
    BookedDatesQuerySerializer,
    BookedDatesSerializer,
    IncomingReservationsQuerySerializer,
    MyReservationsQuerySerializer,
    ReservationCreateSerializer,
    ReservationSerializer,
    ReservationStatusSerializer,
)
from apps.reservations.services import ReservationService


class ReservationCreateController(APIView):
    """POST /api/v1/reservations/ - book a listing (Renter group)"""

    permission_classes = [IsAuthenticated, HasPermission("reservations.add_reservation")]

    @extend_schema(
        tags=["reservations"],
        summary="Book a listing (Renter)",
        description=(
            "Needs the Renter role. Dates must not overlap a booking that holds them (409 "
            "DATE_IS_OCCUPIED); check-in on another guest's check-out day is allowed. The booking "
            "starts as PENDING."
        ),
        request=ReservationCreateSerializer,
        responses={201: ReservationSerializer, **error_responses(400, 401, 403, 404, 409)},
    )
    def post(self, request: Request) -> Response:
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = ReservationService().create(request.user, **serializer.validated_data)
        return Response(
            ReservationSerializer(reservation, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class MyReservationsController(APIView):
    """GET /api/v1/reservations/my/?state=active|completed - own bookings"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["reservations"],
        summary="My bookings (active or completed)",
        description="Own bookings: `?state=active` or `?state=completed`.",
        parameters=[MyReservationsQuerySerializer, *PAGINATION_PARAMETERS],
        responses={200: paginated(ReservationSerializer), **error_responses(400, 401)},
    )
    def get(self, request: Request) -> Response:
        query = MyReservationsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        reservations = ReservationService().list_for_renter(
            request.user, query.validated_data.get("state")
        )
        return paginated_response(request, reservations, ReservationSerializer, view=self)


class IncomingReservationsController(APIView):
    """GET /api/v1/reservations/incoming/?status=... - bookings of my listings"""

    permission_classes = [IsAuthenticated, IsLessor]

    @extend_schema(
        tags=["reservations"],
        summary="Bookings of my listings, pending first (Lessor)",
        description=(
            "Bookings of the current user's listings, requests waiting for an answer first. "
            "Filter with `?status=`."
        ),
        parameters=[IncomingReservationsQuerySerializer, *PAGINATION_PARAMETERS],
        responses={200: paginated(ReservationSerializer), **error_responses(400, 401, 403)},
    )
    def get(self, request: Request) -> Response:
        query = IncomingReservationsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        reservations = ReservationService().list_incoming(
            request.user, query.validated_data.get("status")
        )
        return paginated_response(request, reservations, ReservationSerializer, view=self)


class ReservationDetailController(APIView):
    """GET /api/v1/reservations/{id}/ - visible to the renter and the listing owner"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["reservations"],
        operation_id="reservations_detail",
        summary="Booking details (renter or listing owner)",
        description="Visible to the guest and the listing owner only; others get 404.",
        responses={200: ReservationSerializer, **error_responses(401, 404)},
    )
    def get(self, request: Request, pk: int) -> Response:
        reservation = ReservationService().get_for_participant(pk, request.user)
        return Response(ReservationSerializer(reservation, context={"request": request}).data)


class ReservationStatusController(APIView):
    """PATCH /api/v1/reservations/{id}/status/ - {"status": "..."}

    Renter: cancel. Lessor: confirm, reject, check in. Rules: ReservationService.
    """

    permission_classes = [IsAuthenticated, HasPermission("reservations.change_reservation")]

    @extend_schema(
        tags=["reservations"],
        summary="Change status: cancel (renter); confirm, reject, check in (lessor)",
        description=(
            "Guest: cancel (a confirmed booking no later than 2 days before check-in). Owner: "
            "confirm or reject a pending request, check in during the stay, cancel before the "
            "check-in day. An unanswered request past its deadline gives 409 RESERVATION_EXPIRED."
        ),
        request=ReservationStatusSerializer,
        responses={200: ReservationSerializer, **error_responses(400, 401, 403, 404, 409)},
    )
    def patch(self, request: Request, pk: int) -> Response:
        serializer = ReservationStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = ReservationService().change_status(
            request.user, pk, serializer.validated_data["status"]
        )
        return Response(ReservationSerializer(reservation, context={"request": request}).data)


class BookedDatesController(APIView):
    """GET /api/v1/reservations/booked-dates/?listing_id=... - occupied periods (public)"""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["reservations"],
        operation_id="reservations_booked_dates",
        summary="Occupied dates of a listing (booking calendar)",
        description=(
            "Periods held by bookings (confirmed, checked in, or requests still waiting for "
            "an answer), from today to the last possible check-out. end_date is the "
            "check-out day: free for a new check-in. Hidden listings: owner only."
        ),
        parameters=[BookedDatesQuerySerializer],
        responses={200: BookedDatesSerializer, **error_responses(400, 404)},
    )
    def get(self, request: Request) -> Response:
        query = BookedDatesQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = ReservationService().booked_dates(query.validated_data["listing_id"], request.user)
        return Response(BookedDatesSerializer(data).data)
