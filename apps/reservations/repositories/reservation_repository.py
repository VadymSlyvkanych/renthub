from datetime import date
from decimal import Decimal

from apps.listings.models import Listing
from apps.reservations.constants.reservation_constants import NON_BLOCKING_STATUSES
from apps.reservations.models import Reservation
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
        total_price: Decimal,
    ) -> Reservation:
        return Reservation.objects.create(
            listing=listing,
            user=user,
            start_date=start_date,
            end_date=end_date,
            total_price=total_price,
        )
