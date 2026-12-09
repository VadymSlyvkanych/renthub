from rest_framework import serializers

from apps.listings.constants.photo_constants import PHOTO_MAX_PER_LISTING
from apps.listings.models import ListingPhoto


class ListingPhotoSerializer(serializers.ModelSerializer):
    """Output DTO. url is relative (/media/...): the API and files share a domain."""

    url = serializers.SerializerMethodField()

    class Meta:
        model = ListingPhoto
        fields = ["id", "url", "position"]
        read_only_fields = fields

    def get_url(self, obj: ListingPhoto) -> str:
        return obj.image.url


class ListingPhotoUploadSerializer(serializers.Serializer):
    """Input DTO (multipart/form-data). That the file is a real image of an
    allowed format and size is checked by ListingPhotoService."""

    image = serializers.FileField()


class ListingPhotoOrderSerializer(serializers.Serializer):
    photo_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), max_length=PHOTO_MAX_PER_LISTING
    )
