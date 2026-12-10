from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.common.errors import AppError
from apps.listings.models import Listing
from apps.listings.services import ListingService
from apps.reservations.choices import ReservationStatus
from apps.reservations.constants.reservation_constants import (
    ACTION_ORDER,
    CANCELLATION_DEADLINE_DAYS,
    LESSOR_TRANSITIONS,
    MAX_ADVANCE_DAYS,
    MAX_NIGHTS,
    RENTER_TRANSITIONS,
    STATE_ACTIVE,
    STATE_COMPLETED,
)
from apps.reservations.errors import (
    BookingTooFarAheadError,
    CannotBookOwnListingError,
    CantBeCanceledError,
    CheckInTooEarlyError,
    CheckInTooLateError,
    DateInPastError,
    DateIsOccupiedError,
    InvalidStatusTransitionError,
    LessorCantCancelError,
    ReservationExpiredError,
    ReservationNotFoundError,
    StartDateGreaterEndDateError,
    StatusNotAllowedForRoleError,
    StayTooLongError,
)
from apps.reservations.models import Reservation
from apps.reservations.repositories import ReservationRepository
from apps.users.choices import RoleChoices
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

    def booked_dates(self, listing_id: int, user: User | AnonymousUser) -> dict:
        """Occupied periods of a listing for the booking calendar: from today
        to the last possible check-out (MAX_ADVANCE_DAYS + MAX_NIGHTS).
        Uses the same "holds its dates" rule as the overlap check, so the
        calendar and booking agree. Hidden listings: owner only (else 404)."""
        listing = self.listing_service.get_visible(listing_id, user)
        today = timezone.localdate()
        until = today + timedelta(days=MAX_ADVANCE_DAYS + MAX_NIGHTS)
        return {
            "listing_id": listing.pk,
            "from_date": today,
            "to_date": until,
            # The rules a calendar needs to offer only bookable dates
            # (the server checks them again when booking).
            "last_check_in": today + timedelta(days=MAX_ADVANCE_DAYS),
            "max_nights": MAX_NIGHTS,
            "periods": self.repository.booked_periods(listing.pk, today, until),
        }

    def get_for_participant(self, pk: int, user: User | AnonymousUser) -> Reservation:
        """A reservation is visible to its renter and to the listing owner only."""
        reservation = self.repository.get_by_id(pk)
        if reservation is None or not self._is_participant(reservation, user):
            raise ReservationNotFoundError()
        return reservation

    def list_for_renter(self, user: User, state: str | None) -> QuerySet[Reservation]:
        """Own reservations. active: upcoming/current stays, soonest first;
        completed: finished, canceled, rejected or expired, newest first."""
        queryset = self.repository.by_user(user)
        now = timezone.now()
        today = timezone.localdate(now)
        if state == STATE_ACTIVE:
            return self.repository.active_of(queryset, now, today).order_by("start_date", "id")
        if state == STATE_COMPLETED:
            return self.repository.completed_of(queryset, now, today).order_by("-start_date", "-id")
        return queryset.order_by("-start_date", "-id")

    def list_incoming(self, owner: User, status: str | None) -> QuerySet[Reservation]:
        """Reservations of the owner's listings, pending ones first. The status
        filter uses the effective status: an overdue request counts as EXPIRED."""
        return self.repository.incoming_for_owner(owner, status, timezone.now())

    # ---------- status changes ----------

    def change_status(self, user: User, pk: int, new_status: str) -> Reservation:
        with transaction.atomic():
            # Lock the row: two simultaneous changes (e.g. cancel vs confirm)
            # are applied one after another against the fresh status.
            reservation = self.repository.get_for_update(pk)
            if reservation is None or not self._is_participant(reservation, user):
                raise ReservationNotFoundError()

            role = self._role_of(reservation, user)
            if new_status not in self._role_targets(role):
                raise StatusNotAllowedForRoleError()

            # An unanswered request past its deadline can't be confirmed or
            # canceled any more: record that it expired, then report it.
            expired = reservation.is_overdue()
            if expired:
                self.repository.update_status(reservation, ReservationStatus.EXPIRED)
            else:
                self._check_change(reservation, role, new_status)
                canceled_by = role if new_status == ReservationStatus.CANCELED else ""
                return self.repository.update_status(reservation, new_status, canceled_by)
        # Raised after the commit, so the EXPIRED status is saved.
        raise ReservationExpiredError()

    # ---------- what a user may do now (for clients) ----------

    def available_actions(self, reservation: Reservation, user: User | AnonymousUser) -> list[str]:
        """Statuses `user` could set right now: exactly the checks of
        change_status, without changing anything. Clients show buttons from it
        instead of repeating the rules."""
        if not self._is_participant(reservation, user) or reservation.is_overdue():
            return []
        role = self._role_of(reservation, user)
        actions = []
        for new_status in ACTION_ORDER:
            if new_status not in self._role_targets(role):
                continue
            try:
                self._check_change(reservation, role, new_status)
            except AppError:
                continue
            actions.append(new_status)
        return actions

    @staticmethod
    def can_review(reservation: Reservation, user: User | AnonymousUser) -> bool:
        """The guest may review this stay now (ReviewService.create checks the same)."""
        return (
            user.pk == reservation.user_id
            and reservation.is_reviewable(timezone.localdate())
            and not getattr(reservation, "has_review", False)
        )

    @staticmethod
    def _role_of(reservation: Reservation, user: User | AnonymousUser) -> str:
        return RoleChoices.RENTER if reservation.user_id == user.pk else RoleChoices.LESSOR

    @staticmethod
    def _role_targets(role: str) -> set[str]:
        transitions = RENTER_TRANSITIONS if role == RoleChoices.RENTER else LESSOR_TRANSITIONS
        return set().union(*transitions.values())

    def _check_change(self, reservation: Reservation, role: str, new_status: str) -> None:
        """The state machine and the date rules; raises a domain error."""
        transitions = RENTER_TRANSITIONS if role == RoleChoices.RENTER else LESSOR_TRANSITIONS
        if new_status not in transitions.get(reservation.status, set()):
            raise InvalidStatusTransitionError(
                f"Cannot change status from {reservation.status} to {new_status}."
            )
        self._check_dates_for_status(reservation, new_status, role)

    def change_status_on_behalf(self, pk: int, new_status: str, role: str) -> Reservation:
        """Status change from the admin site, with all the usual rules: applied
        as the renter or as the listing owner (role)."""
        reservation = self.repository.get_by_id(pk)
        if reservation is None:
            raise ReservationNotFoundError()
        actor = reservation.user if role == RoleChoices.RENTER else reservation.listing.owner
        return self.change_status(actor, pk, new_status)

    def expire_overdue(self) -> int:
        """Mark PENDING requests the lessor did not answer in time as EXPIRED.

        Run periodically (manage.py expire_reservations). Between runs an overdue
        request already frees its dates and can't be confirmed: the same rule is
        applied when reading.
        """
        return self.repository.expire_overdue(timezone.now())

    @staticmethod
    def _check_dates_for_status(reservation: Reservation, new_status: str, role: str) -> None:
        today = timezone.localdate()
        if new_status == ReservationStatus.CANCELED:
            if role == RoleChoices.RENTER:
                # The deadline protects the lessor's confirmed booking; a request
                # nobody has accepted yet can always be withdrawn.
                deadline = reservation.start_date - timedelta(days=CANCELLATION_DEADLINE_DAYS)
                if reservation.status == ReservationStatus.CONFIRMED and today > deadline:
                    raise CantBeCanceledError()
            elif today >= reservation.start_date:
                raise LessorCantCancelError()
        if new_status == ReservationStatus.CHECKED_IN:
            # Only during the stay: from the check-in day to the night before check-out.
            if today < reservation.start_date:
                raise CheckInTooEarlyError()
            if today >= reservation.end_date:
                raise CheckInTooLateError()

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
        today = timezone.localdate()
        if start_date < today:
            raise DateInPastError()
        if (start_date - today).days > MAX_ADVANCE_DAYS:
            raise BookingTooFarAheadError()
        if start_date >= end_date:
            raise StartDateGreaterEndDateError()
        if (end_date - start_date).days > MAX_NIGHTS:
            raise StayTooLongError()
