from rest_framework import serializers

from apps.listings.models import Listing
from apps.listings.serializers.address_serializer import AddressSerializer


class ListingWriteSerializer(serializers.ModelSerializer):
    """Input DTO for create (all fields) and update (partial=True).

    Model validators (price > 0, rooms 1-50, choices, postal code) are applied
    automatically. `owner` is never taken from the request body.
    """

    address = AddressSerializer()

    class Meta:
        model = Listing
        fields = ["title", "description", "price", "rooms", "property_type", "address"]


class ListingAvailabilitySerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ListingOwnerSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    first_name = serializers.CharField()


class ListingSerializer(serializers.ModelSerializer):
    """Output DTO."""

    owner = ListingOwnerSerializer(read_only=True)
    address = AddressSerializer(read_only=True)
    property_type_name = serializers.CharField(source="get_property_type_display", read_only=True)

    class Meta:
        model = Listing
        fields = [
            "id",
            "title",
            "description",
            "price",
            "rooms",
            "property_type",
            "property_type_name",
            "is_active",
            "owner",
            "address",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
