from django.conf import settings
from django.db import models

from apps.listings.models import Listing
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import (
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
    # Price snapshot at booking time: later price changes do not affect it.
    total_price = models.DecimalField(
        max_digits=TOTAL_PRICE_MAX_DIGITS,
        decimal_places=TOTAL_PRICE_DECIMAL_PLACES,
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
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.listing_id}: {self.start_date} → {self.end_date} ({self.status})"

    @property
    def nights(self) -> int:
        return (self.end_date - self.start_date).days
