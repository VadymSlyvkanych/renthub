from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import HasPermission
from apps.reservations.serializers import ReservationCreateSerializer, ReservationSerializer
from apps.reservations.services import ReservationService


class ReservationCreateController(APIView):
    """POST /api/v1/reservations/ - book a listing (Renter group)"""

    permission_classes = [IsAuthenticated, HasPermission("reservations.add_reservation")]

    def post(self, request: Request) -> Response:
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = ReservationService().create(request.user, **serializer.validated_data)
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)
