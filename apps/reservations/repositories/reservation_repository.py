from datetime import date, datetime
from decimal import Decimal

from django.db.models import Case, Exists, IntegerField, OuterRef, Q, QuerySet, Value, When

from apps.listings.models import Listing
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import INCOMING_STATUS_ORDER
from apps.reservations.models import Reservation
from apps.reservations.models.reservation import ReservationQuerySet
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
        return Reservation.objects.overlapping(listing_id, start_date, end_date).exists()

    def booked_periods(self, listing_id: int, start: date, end: date) -> list[dict[str, date]]:
        """Periods of the listing's bookings that hold dates and touch [start, end].
        Only the dates: who booked and the status stay private."""
        return list(
            Reservation.objects.holding()
            .filter(listing_id=listing_id, end_date__gt=start, start_date__lte=end)
            .order_by("start_date", "id")
            .values("start_date", "end_date")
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

    @staticmethod
    def _active_q(now: datetime, today: date) -> Q:
        # Still in play and the check-out day has not come yet.
        return ReservationQuerySet.holding_q(now) & Q(end_date__gt=today)

    def active_of(
        self, queryset: QuerySet[Reservation], now: datetime, today: date
    ) -> QuerySet[Reservation]:
        return queryset.filter(self._active_q(now, today))

    def completed_of(
        self, queryset: QuerySet[Reservation], now: datetime, today: date
    ) -> QuerySet[Reservation]:
        return queryset.exclude(self._active_q(now, today))

    def incoming_for_owner(
        self, owner: User, status: str | None, now: datetime
    ) -> QuerySet[Reservation]:
        queryset = self._base_queryset().filter(listing__owner=owner)
        # Filter and sort by the effective status: an overdue request is EXPIRED
        # even before expire_reservations has stored that.
        overdue = ReservationQuerySet.overdue_q(now)
        if status == ReservationStatus.PENDING:
            queryset = queryset.filter(status=status).exclude(overdue)
        elif status == ReservationStatus.EXPIRED:
            queryset = queryset.filter(Q(status=status) | overdue)
        elif status:
            queryset = queryset.filter(status=status)
        rank = {value: position for position, value in enumerate(INCOMING_STATUS_ORDER)}
        status_rank = Case(
            When(overdue, then=Value(rank[ReservationStatus.EXPIRED])),
            *[When(status=value, then=Value(position)) for value, position in rank.items()],
            output_field=IntegerField(),
        )
        return queryset.order_by(status_rank, "start_date", "id")

    def update_status(
        self, reservation: Reservation, status: str, canceled_by: str = ""
    ) -> Reservation:
        reservation.status = status
        reservation.canceled_by = canceled_by
        reservation.save(update_fields=["status", "canceled_by", "updated_at"])
        return reservation

    def expire_overdue(self, now: datetime) -> int:
        """Mark unanswered requests past their deadline as EXPIRED. One UPDATE."""
        return Reservation.objects.overdue(now).update(
            status=ReservationStatus.EXPIRED, updated_at=now
        )
