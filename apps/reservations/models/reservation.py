from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.listings.constants.listing_constants import PRICE_DECIMAL_PLACES, PRICE_MAX_DIGITS
from apps.listings.models import Listing
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import (
    MAX_NIGHTS,
    MIN_AMOUNT,
    TOTAL_PRICE_DECIMAL_PLACES,
    TOTAL_PRICE_MAX_DIGITS,
)


class Reservation(models.Model):
    """A booking of a listing by a renter.

    start_date is the check-in day, end_date the check-out day: the stay has
    (end_date - start_date) nights, and back-to-back bookings do not overlap.
    """

    listing = models.ForeignKey(
        Listing,
        # A listing with bookings cannot be deleted: hide it instead.
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=ReservationStatus.choices,
        default=ReservationStatus.PENDING,
    )
    # Snapshot of the listing's price per night at booking time: later price
    # changes do not affect existing bookings, and the total can be explained.
    price_per_night = models.DecimalField(
        max_digits=PRICE_MAX_DIGITS,
        decimal_places=PRICE_DECIMAL_PLACES,
        validators=[MinValueValidator(MIN_AMOUNT)],
    )
    # What the guest pays. Kept as its own field (not computed) so that
    # discounts or fees can be added later without changing old bookings.
    total_price = models.DecimalField(
        max_digits=TOTAL_PRICE_MAX_DIGITS,
        decimal_places=TOTAL_PRICE_DECIMAL_PLACES,
        validators=[MinValueValidator(MIN_AMOUNT)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "reservations"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["listing", "start_date", "end_date"], name="reservation_dates_idx"
            ),
            models.Index(fields=["user", "status"], name="reservation_user_status_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="reservation_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gt=0), name="reservation_total_price_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(price_per_night__gt=0),
                name="reservation_price_per_night_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.listing_id}: {self.start_date} → {self.end_date} ({self.status})"

    @property
    def nights(self) -> int:
        return (self.end_date - self.start_date).days

    def clean(self) -> None:
        """Model-level checks (admin forms, full_clean()).

        Money is Decimal, so nights x price is exact and can be compared with ==.
        Current rule: total = price per night x nights. With discounts this
        becomes "price x nights - discount" and is checked here the same way.
        """
        super().clean()
        if not (self.start_date and self.end_date):
            return
        if self.nights > MAX_NIGHTS:
            raise ValidationError({"end_date": f"A stay can be at most {MAX_NIGHTS} nights."})
        if self.price_per_night is not None and self.total_price is not None and self.nights > 0:
            expected = self.price_per_night * self.nights
            if self.total_price != expected:
                raise ValidationError(
                    {"total_price": f"Must be price per night x nights = {expected}."}
                )
