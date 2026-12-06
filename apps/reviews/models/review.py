from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.common.db_constraints import max_length_check
from apps.listings.models import Listing
from apps.reservations.constants.reservation_constants import ACCEPTED_STATUSES
from apps.reservations.models import Reservation
from apps.reviews.constants.review_constants import (
    COMMENT_MAX_LENGTH,
    MAX_RATING,
    MIN_RATING,
)
from apps.reviews.errors import StayNotAcceptedError, StayNotFinishedError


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
    # Validator for full_clean()/admin, CHECK constraint for the database
    # (a TextField's max_length alone is not enforced by either).
    comment = models.TextField(
        max_length=COMMENT_MAX_LENGTH,
        validators=[MaxLengthValidator(COMMENT_MAX_LENGTH)],
    )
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
            max_length_check("comment", COMMENT_MAX_LENGTH, name="review_comment_max_length"),
        ]

    def __str__(self) -> str:
        return f"{self.rating}★ for listing {self.listing_id} by user {self.user_id}"

    def clean_fields(self, exclude=None) -> None:
        # listing and user are copies of the reservation's (for fast queries):
        # filled in before the "required field" checks, as the admin form
        # does not show them.
        if self.reservation_id:
            if self.listing_id is None:
                self.listing_id = self.reservation.listing_id
            if self.user_id is None:
                self.user_id = self.reservation.user_id
        super().clean_fields(exclude=exclude)

    def clean(self) -> None:
        """Model-level checks: run by full_clean() and admin forms, which save
        without going through ReviewService."""
        super().clean()
        if not self.reservation_id:
            return
        reservation = self.reservation
        # Otherwise the review would count in another listing's rating.
        if (self.listing_id, self.user_id) != (reservation.listing_id, reservation.user_id):
            raise ValidationError("Listing and author must be those of the reservation.")
        if reservation.status not in ACCEPTED_STATUSES:
            raise ValidationError(StayNotAcceptedError.default_detail)
        if reservation.end_date > timezone.localdate():
            raise ValidationError(StayNotFinishedError.default_detail)
