from rest_framework import serializers

from apps.reservations.models import Reservation


class ReservationCreateSerializer(serializers.Serializer):
    """Input DTO. Business rules (dates, overlap) are checked in ReservationService."""

    listing_id = serializers.IntegerField(min_value=1)
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class ReservationListingSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()


class ReservationSerializer(serializers.ModelSerializer):
    """Output DTO."""

    listing = ReservationListingSerializer(read_only=True)
    nights = serializers.IntegerField(read_only=True)
    status_name = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "listing",
            "start_date",
            "end_date",
            "nights",
            "total_price",
            "status",
            "status_name",
            "created_at",
        ]
        read_only_fields = fields
