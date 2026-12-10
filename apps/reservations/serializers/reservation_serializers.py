from django.contrib.auth.models import AnonymousUser
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import STATE_CHOICES
from apps.reservations.models import Reservation
from apps.reservations.services import ReservationService


class ReservationCreateSerializer(serializers.Serializer):
    """Input DTO. Business rules (dates, overlap) are checked in ReservationService."""

    listing_id = serializers.IntegerField(min_value=1)
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class ReservationStatusSerializer(serializers.Serializer):
    """Input DTO for PATCH /status/. Transition rules live in ReservationService."""

    status = serializers.ChoiceField(choices=ReservationStatus.choices)


class MyReservationsQuerySerializer(serializers.Serializer):
    state = serializers.ChoiceField(choices=STATE_CHOICES, required=False)


class IncomingReservationsQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReservationStatus.choices, required=False)


class ReservationGuestSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()  # may be empty: show username then


class ReservationListingSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()


class ReservationSerializer(serializers.ModelSerializer):
    """Output DTO."""

    listing = ReservationListingSerializer(read_only=True)
    guest = ReservationGuestSerializer(source="user", read_only=True)
    nights = serializers.IntegerField(read_only=True)
    # Effective status: an overdue request is shown as EXPIRED right away.
    status = serializers.ChoiceField(
        source="effective_status", choices=ReservationStatus.choices, read_only=True
    )
    status_name = serializers.SerializerMethodField()
    has_review = serializers.SerializerMethodField()
    # What the requesting user can do now: buttons come from the server's rules.
    available_actions = serializers.SerializerMethodField()
    can_review = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = [
            "id",
            "listing",
            "guest",
            "start_date",
            "end_date",
            "nights",
            "price_per_night",
            "total_price",
            "status",
            "status_name",
            "canceled_by",
            "has_review",
            "available_actions",
            "can_review",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status_name(self, obj: Reservation) -> str:
        return ReservationStatus(obj.effective_status).label

    @extend_schema_field(
        serializers.ListField(child=serializers.ChoiceField(choices=ReservationStatus.choices))
    )
    def get_available_actions(self, obj: Reservation) -> list[str]:
        return ReservationService().available_actions(obj, self._user())

    def get_can_review(self, obj: Reservation) -> bool:
        return ReservationService.can_review(obj, self._user())

    def _user(self):
        request = self.context.get("request")
        return request.user if request else AnonymousUser()

    def get_has_review(self, obj: Reservation) -> bool:
        # Annotated by ReservationRepository; a just-created reservation has no review.
        return bool(getattr(obj, "has_review", False))


class BookedDatesQuerySerializer(serializers.Serializer):
    listing_id = serializers.IntegerField(min_value=1)


class BookedPeriodSerializer(serializers.Serializer):
    # start_date: first occupied night; end_date: check-out day (free for a new check-in).
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class BookedDatesSerializer(serializers.Serializer):
    """Output DTO of the booking calendar."""

    listing_id = serializers.IntegerField()
    from_date = serializers.DateField()
    to_date = serializers.DateField()
    last_check_in = serializers.DateField()
    max_nights = serializers.IntegerField()
    periods = BookedPeriodSerializer(many=True)
