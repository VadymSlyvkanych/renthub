from datetime import date
from decimal import Decimal

from django.db.models import Case, Exists, IntegerField, OuterRef, QuerySet, Value, When

from apps.listings.models import Listing
from apps.reservations.constants.reservation_constants import (
    BLOCKING_STATUSES,
    INCOMING_STATUS_ORDER,
    NON_BLOCKING_STATUSES,
)
from apps.reservations.models import Reservation
from apps.reviews.models import Review
from apps.users.models import User


class ReservationRepository:
    """Database access for reservations. Receives already validated data only."""

    def lock_listing(self, listing_id: int) -> None:
        """Lock the listing row until the end of the transaction.

        Concurrent bookings of the same listing wait here, so the overlap check
        and the insert below can't interleave (MySQL; SQLite serializes writes anyway).
        """
        Listing.objects.select_for_update().filter(pk=listing_id).first()

    def has_overlap(self, listing_id: int, start_date: date, end_date: date) -> bool:
        # Two stays overlap if each starts before the other ends.
        # Check-out day == next check-in day is not an overlap.
        return (
            Reservation.objects.filter(
                listing_id=listing_id,
                start_date__lt=end_date,
                end_date__gt=start_date,
            )
            .exclude(status__in=NON_BLOCKING_STATUSES)
            .exists()
        )

    def create(
        self,
        listing: Listing,
        user: User,
        start_date: date,
        end_date: date,
        price_per_night: Decimal,
        total_price: Decimal,
    ) -> Reservation:
        return Reservation.objects.create(
            listing=listing,
            user=user,
            start_date=start_date,
            end_date=end_date,
            price_per_night=price_per_night,
            total_price=total_price,
        )

    def _base_queryset(self) -> QuerySet[Reservation]:
        # has_review: computed in the same query (EXISTS), lets clients hide the review form.
        return Reservation.objects.select_related("listing", "user").annotate(
            has_review=Exists(Review.objects.filter(reservation=OuterRef("pk")))
        )

    def get_by_id(self, pk: int) -> Reservation | None:
        return self._base_queryset().filter(pk=pk).first()

    def get_for_update(self, pk: int) -> Reservation | None:
        """Load and lock the reservation row (only it, not the joined rows)."""
        return self._base_queryset().select_for_update(of=("self",)).filter(pk=pk).first()

    def by_user(self, user: User) -> QuerySet[Reservation]:
        return self._base_queryset().filter(user=user)

    def active_of(self, queryset: QuerySet[Reservation], today: date) -> QuerySet[Reservation]:
        # Still in play and the check-out day has not come yet.
        return queryset.filter(status__in=BLOCKING_STATUSES, end_date__gt=today)

    def completed_of(self, queryset: QuerySet[Reservation], today: date) -> QuerySet[Reservation]:
        return queryset.exclude(status__in=BLOCKING_STATUSES, end_date__gt=today)

    def incoming_for_owner(self, owner: User, status: str | None) -> QuerySet[Reservation]:
        queryset = self._base_queryset().filter(listing__owner=owner)
        if status:
            queryset = queryset.filter(status=status)
        status_rank = Case(
            *[
                When(status=value, then=Value(rank))
                for rank, value in enumerate(INCOMING_STATUS_ORDER)
            ],
            output_field=IntegerField(),
        )
        return queryset.order_by(status_rank, "start_date", "id")

    def update_status(self, reservation: Reservation, status: str) -> Reservation:
        reservation.status = status
        reservation.save(update_fields=["status", "updated_at"])
        return reservation
