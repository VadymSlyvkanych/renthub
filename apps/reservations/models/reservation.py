from datetime import date, datetime, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.common.db_constraints import choices_check, is_choice
from apps.listings.constants.listing_constants import PRICE_DECIMAL_PLACES, PRICE_MAX_DIGITS
from apps.listings.models import Listing
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import (
    ACCEPTED_STATUSES,
    BLOCKING_STATUSES,
    MAX_NIGHTS,
    MIN_AMOUNT,
    PENDING_RESPONSE_HOURS,
    TOTAL_PRICE_DECIMAL_PLACES,
    TOTAL_PRICE_MAX_DIGITS,
)
from apps.reservations.errors import (
    CannotBookOwnListingError,
    DateIsOccupiedError,
    StartDateGreaterEndDateError,
    StayTooLongError,
)
from apps.users.choices import RoleChoices


def response_cutoff(now: datetime) -> datetime:
    """PENDING requests created at or before this moment have expired."""
    return now - timedelta(hours=PENDING_RESPONSE_HOURS)


class ReservationQuerySet(models.QuerySet["Reservation"]):
    """The "expired request" rule exists twice: as SQL here (lists, overlap
    checks, the expire command) and in Python in Reservation.is_overdue()
    (a single loaded booking). Keep them in sync."""

    @staticmethod
    def holding_q(now: datetime) -> models.Q:
        """Bookings still in play: accepted ones, and requests within their
        response deadline. Canceled, rejected and expired ones free their dates
        (an overdue PENDING one too, even before expire_reservations marks it)."""
        fresh_request = models.Q(
            status=ReservationStatus.PENDING,
            created_at__gt=response_cutoff(now),
            start_date__gte=timezone.localdate(now),
        )
        return models.Q(status__in=ACCEPTED_STATUSES) | fresh_request

    def holding(self, now: datetime | None = None) -> models.QuerySet:
        return self.filter(self.holding_q(now or timezone.now()))

    @staticmethod
    def overdue_q(now: datetime) -> models.Q:
        """PENDING requests the lessor did not answer in time: 48 hours have
        passed or the check-in day is over."""
        return models.Q(status=ReservationStatus.PENDING) & (
            models.Q(created_at__lte=response_cutoff(now))
            | models.Q(start_date__lt=timezone.localdate(now))
        )

    def overdue(self, now: datetime | None = None) -> models.QuerySet:
        return self.filter(self.overdue_q(now or timezone.now()))

    def overlapping(self, listing_id: int, start_date: date, end_date: date) -> models.QuerySet:
        """Bookings of the listing that hold any night of [start_date, end_date).

        Two stays overlap if each starts before the other ends: check-out day ==
        next check-in day is not an overlap. Used by the booking service and by
        clean() (admin).
        """
        return self.holding().filter(
            listing_id=listing_id,
            start_date__lt=end_date,
            end_date__gt=start_date,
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
    # Who canceled the booking (set exactly when status is CANCELED): a lessor's
    # cancellation is the lessor's fault, not the guest's.
    canceled_by = models.CharField(max_length=10, choices=RoleChoices.choices, blank=True)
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

    objects = ReservationQuerySet.as_manager()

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
            choices_check("status", ReservationStatus, name="reservation_status_valid"),
            # canceled_by holds a role exactly when the booking is canceled.
            models.CheckConstraint(
                condition=(
                    models.Q(
                        is_choice("canceled_by", RoleChoices),
                        status=ReservationStatus.CANCELED,
                    )
                    | (~models.Q(status=ReservationStatus.CANCELED) & models.Q(canceled_by=""))
                ),
                name="reservation_canceled_by_matches_status",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.listing_id}: {self.start_date} → {self.end_date} ({self.status})"

    @property
    def effective_status(self) -> str:
        """The status as users should see it: an overdue request is EXPIRED
        already, even before expire_reservations stores that."""
        return ReservationStatus.EXPIRED if self.is_overdue() else self.status

    def is_reviewable(self, today: date) -> bool:
        """The stay can be reviewed: accepted by the lessor and the check-out
        day has come (ReviewService adds: by its guest, only once)."""
        return self.status in ACCEPTED_STATUSES and self.end_date <= today

    def is_overdue(self, now: datetime | None = None) -> bool:
        """Python twin of ReservationQuerySet.overdue() for a loaded booking."""
        now = now or timezone.now()
        return self.status == ReservationStatus.PENDING and (
            self.created_at <= response_cutoff(now) or self.start_date < timezone.localdate(now)
        )

    @property
    def nights(self) -> int:
        return (self.end_date - self.start_date).days

    def clean(self) -> None:
        """Model-level checks: run by full_clean() and admin forms, which save
        without going through ReservationService.

        Only rules that hold whatever "today" is live here; date-in-the-past,
        cancellation deadline and status transitions stay in the service.
        Money is Decimal, so nights x price is exact and can be compared with ==.
        Current rule: total = price per night x nights. With discounts this
        becomes "price x nights - discount" and is checked here the same way.
        """
        super().clean()
        if self.listing_id and self.user_id and self.listing.owner_id == self.user_id:
            raise ValidationError({"user": CannotBookOwnListingError.default_detail})
        if not (self.start_date and self.end_date):
            return
        if self.nights <= 0:
            raise ValidationError({"end_date": StartDateGreaterEndDateError.default_detail})
        if self.nights > MAX_NIGHTS:
            raise ValidationError({"end_date": StayTooLongError.default_detail})
        if self.listing_id and self.status in BLOCKING_STATUSES:
            others = Reservation.objects.overlapping(
                self.listing_id, self.start_date, self.end_date
            ).exclude(pk=self.pk)
            if others.exists():
                raise ValidationError(DateIsOccupiedError.default_detail)
        if self.price_per_night is not None and self.total_price is not None:
            expected = self.price_per_night * self.nights
            if self.total_price != expected:
                raise ValidationError(
                    {"total_price": f"Must be price per night x nights = {expected}."}
                )
