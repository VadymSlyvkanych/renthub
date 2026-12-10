from django.core.files.storage import default_storage
from rest_framework import serializers

from apps.listings.constants.listing_constants import ADDRESS_FIELD, LOCKED_LISTING_FIELDS
from apps.listings.models import Listing
from apps.listings.serializers.address_serializer import AddressSerializer
from apps.listings.serializers.photo_serializers import ListingPhotoSerializer
from apps.reviews.constants.review_constants import AVG_RATING_DECIMALS


class ListingWriteSerializer(serializers.ModelSerializer):
    """Input DTO for create (all fields) and update (partial=True).

    Model validators (price > 0, rooms 1-50, choices, postal code) are applied
    automatically. `owner` is never taken from the request body.
    """

    address = AddressSerializer()

    class Meta:
        model = Listing
        fields = ["title", "description", "price", "rooms", "property_type", "address"]

    # This serializer only validates input. DRF can't save the nested address
    # by itself, so listing + address are written by ListingService.
    def create(self, validated_data):
        raise NotImplementedError("Only validates input. Save via ListingService.create().")

    def update(self, instance, validated_data):
        raise NotImplementedError("Only validates input. Save via ListingService.update().")


class ListingAvailabilitySerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ListingOwnerSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()  # may be empty: show username then


class ListingSerializer(serializers.ModelSerializer):
    """Output DTO."""

    owner = ListingOwnerSerializer(read_only=True)
    address = AddressSerializer(read_only=True)
    property_type_name = serializers.CharField(source="get_property_type_display", read_only=True)
    avg_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    views_count = serializers.SerializerMethodField()
    cover_url = serializers.SerializerMethodField()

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
            "avg_rating",
            "reviews_count",
            "views_count",
            "cover_url",
            "owner",
            "address",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    # Annotated by ListingRepository; a just-created listing has no annotations yet.
    def get_avg_rating(self, obj: Listing) -> float | None:
        value = getattr(obj, "avg_rating", None)
        return None if value is None else round(float(value), AVG_RATING_DECIMALS)

    def get_reviews_count(self, obj: Listing) -> int:
        return getattr(obj, "reviews_count", 0)

    def get_views_count(self, obj: Listing) -> int:
        return getattr(obj, "views_count", 0)

    def get_cover_url(self, obj: Listing) -> str | None:
        name = getattr(obj, "cover_image", None)
        return default_storage.url(name) if name else None


class ListingDetailSerializer(ListingSerializer):
    """Output DTO of one listing: all photos in display order, and which fields
    can't be changed any more (ListingService.update rule, for edit forms)."""

    photos = ListingPhotoSerializer(many=True, read_only=True)
    locked_fields = serializers.SerializerMethodField()

    class Meta(ListingSerializer.Meta):
        fields = [*ListingSerializer.Meta.fields, "photos", "locked_fields"]
        read_only_fields = fields

    def get_locked_fields(self, obj: Listing) -> list[str]:
        # Annotated by ListingRepository.get_by_id; a just-created listing has none.
        if getattr(obj, "has_bookings", False) or getattr(obj, "has_reviews", False):
            return [*LOCKED_LISTING_FIELDS, ADDRESS_FIELD]
        return []
