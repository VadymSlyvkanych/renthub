from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.listings.models import Listing
from apps.reservations.models import Reservation
from apps.reviews.constants.review_constants import MAX_RATING, MIN_RATING


class Review(models.Model):
    """A guest's review of a stay. One review per reservation."""

    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT, related_name="review")
    # Denormalized from the reservation for fast "reviews of a listing" queries.
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reviews"
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(MIN_RATING), MaxValueValidator(MAX_RATING)]
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reviews"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["listing", "-created_at"], name="review_listing_created_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=MIN_RATING, rating__lte=MAX_RATING),
                name="review_rating_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.rating}★ for listing {self.listing_id} by user {self.user_id}"
