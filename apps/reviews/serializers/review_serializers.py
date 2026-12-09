from rest_framework import serializers

from apps.reviews.constants.review_constants import COMMENT_MAX_LENGTH, MAX_RATING, MIN_RATING
from apps.reviews.models import Review


class ReviewCreateSerializer(serializers.Serializer):
    """Input DTO. Who may review and when is checked in ReviewService."""

    reservation_id = serializers.IntegerField(min_value=1)
    rating = serializers.IntegerField(min_value=MIN_RATING, max_value=MAX_RATING)
    comment = serializers.CharField(max_length=COMMENT_MAX_LENGTH)


class ReviewListQuerySerializer(serializers.Serializer):
    listing_id = serializers.IntegerField(min_value=1)


class ReviewAuthorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()  # may be empty: show username then


class ReviewSerializer(serializers.ModelSerializer):
    """Output DTO."""

    author = ReviewAuthorSerializer(source="user", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "listing_id", "reservation_id", "rating", "comment", "author", "created_at"]
        read_only_fields = fields
