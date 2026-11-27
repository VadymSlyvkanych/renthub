from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.listings.models import Listing
from apps.listings.services import ListingService
from apps.reservations.errors import (
    CannotBookOwnListingError,
    DateInPastError,
    DateIsOccupiedError,
    StartDateGreaterEndDateError,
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
                total_price=self.calculate_total_price(listing, start_date, end_date),
            )

    @staticmethod
    def calculate_total_price(listing: Listing, start_date: date, end_date: date) -> Decimal:
        nights = (end_date - start_date).days
        return listing.price * nights

    @staticmethod
    def _validate_dates(start_date: date, end_date: date) -> None:
        # "Today" in the project time zone (Europe/Berlin), not the server's UTC date.
        if start_date < timezone.localdate():
            raise DateInPastError()
        if start_date >= end_date:
            raise StartDateGreaterEndDateError()
