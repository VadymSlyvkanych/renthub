from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.models import Listing
from apps.listings.services import ListingService
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import (
    CANCELLATION_DEADLINE_DAYS,
    LESSOR_TRANSITIONS,
    MAX_NIGHTS,
    RENTER_TRANSITIONS,
    STATE_ACTIVE,
    STATE_COMPLETED,
)
from apps.reservations.errors import (
    CannotBookOwnListingError,
    CantBeCanceledError,
    CheckInTooEarlyError,
    DateInPastError,
    DateIsOccupiedError,
    InvalidStatusTransitionError,
    ReservationNotFoundError,
    StartDateGreaterEndDateError,
    StatusNotAllowedForRoleError,
    StayTooLongError,
)
from apps.reservations.models import Reservation
from apps.reservations.repositories import ReservationRepository
from apps.users.models import User


class ReservationService:
    def __init__(
        self,
        repository: ReservationRepository | None = None,
        listing_service: ListingService | None = None,
    ) -> None:
        self.repository = repository or ReservationRepository()
        self.listing_service = listing_service or ListingService()

    def create(self, user: User, listing_id: int, start_date: date, end_date: date) -> Reservation:
        """Book a listing for [start_date, end_date) — check-in to check-out."""
        self._validate_dates(start_date, end_date)

        # Hidden or unknown listing -> 404 (same rule as for viewing it).
        listing = self.listing_service.get_visible(listing_id, user)
        if listing.owner_id == user.pk:
            raise CannotBookOwnListingError()

        with transaction.atomic():
            self.repository.lock_listing(listing.pk)
            if self.repository.has_overlap(listing.pk, start_date, end_date):
                raise DateIsOccupiedError()
            return self.repository.create(
                listing=listing,
                user=user,
                start_date=start_date,
                end_date=end_date,
                price_per_night=listing.price,  # snapshot at booking time
                total_price=self.calculate_total_price(listing, start_date, end_date),
            )

    # ---------- reading ----------

    def get_for_participant(self, pk: int, user: User | AnonymousUser) -> Reservation:
        """A reservation is visible to its renter and to the listing owner only."""
        reservation = self.repository.get_by_id(pk)
        if reservation is None or not self._is_participant(reservation, user):
            raise ReservationNotFoundError()
        return reservation

    def list_for_renter(self, user: User, state: str | None) -> QuerySet[Reservation]:
        """Own reservations. active: upcoming/current stays, soonest first;
        completed: finished, canceled or rejected, newest first."""
        queryset = self.repository.by_user(user)
        today = timezone.localdate()
        if state == STATE_ACTIVE:
            return self.repository.active_of(queryset, today).order_by("start_date", "id")
        if state == STATE_COMPLETED:
            return self.repository.completed_of(queryset, today).order_by("-start_date", "-id")
        return queryset.order_by("-start_date", "-id")

    def list_incoming(self, owner: User, status: str | None) -> QuerySet[Reservation]:
        """Reservations of the owner's listings, pending ones first."""
        return self.repository.incoming_for_owner(owner, status)

    # ---------- status changes ----------

    def change_status(self, user: User, pk: int, new_status: str) -> Reservation:
        with transaction.atomic():
            # Lock the row: two simultaneous changes (e.g. cancel vs confirm)
            # are applied one after another against the fresh status.
            reservation = self.repository.get_for_update(pk)
            if reservation is None or not self._is_participant(reservation, user):
                raise ReservationNotFoundError()

            is_renter = reservation.user_id == user.pk
            transitions = RENTER_TRANSITIONS if is_renter else LESSOR_TRANSITIONS
            allowed_for_role = set().union(*transitions.values())
            if new_status not in allowed_for_role:
                raise StatusNotAllowedForRoleError()
            if new_status not in transitions.get(reservation.status, set()):
                raise InvalidStatusTransitionError(
                    f"Cannot change status from {reservation.status} to {new_status}."
                )

            self._check_dates_for_status(reservation, new_status)
            return self.repository.update_status(reservation, new_status)

    def change_status_on_behalf(self, pk: int, new_status: str) -> Reservation:
        """Status change from the admin site, with all the usual rules.

        Applied as the participant who may make this change: cancel as the
        renter, confirm / reject / check in as the listing owner.
        """
        reservation = self.repository.get_by_id(pk)
        if reservation is None:
            raise ReservationNotFoundError()
        renter_statuses = set().union(*RENTER_TRANSITIONS.values())
        actor = reservation.user if new_status in renter_statuses else reservation.listing.owner
        return self.change_status(actor, pk, new_status)

    @staticmethod
    def _check_dates_for_status(reservation: Reservation, new_status: str) -> None:
        today = timezone.localdate()
        if new_status == ReservationStatus.CANCELED:
            deadline = reservation.start_date - timedelta(days=CANCELLATION_DEADLINE_DAYS)
            if today > deadline:
                raise CantBeCanceledError()
        if new_status == ReservationStatus.CHECKED_IN and today < reservation.start_date:
            raise CheckInTooEarlyError()

    @staticmethod
    def _is_participant(reservation: Reservation, user: User | AnonymousUser) -> bool:
        return user.pk is not None and user.pk in (
            reservation.user_id,
            reservation.listing.owner_id,
        )

    # ---------- helpers ----------

    @staticmethod
    def calculate_total_price(listing: Listing, start_date: date, end_date: date) -> Decimal:
        """Price per night x nights. Decimal arithmetic: exact, no float rounding."""
        nights = (end_date - start_date).days
        return listing.price * nights

    @staticmethod
    def _validate_dates(start_date: date, end_date: date) -> None:
        # "Today" in the project time zone (Europe/Berlin), not the server's UTC date.
        if start_date < timezone.localdate():
            raise DateInPastError()
        if start_date >= end_date:
            raise StartDateGreaterEndDateError()
        if (end_date - start_date).days > MAX_NIGHTS:
            raise StayTooLongError()
