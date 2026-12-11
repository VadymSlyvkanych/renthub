from typing import Any

from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.db.models import ProtectedError, QuerySet

from apps.analytics.services import SearchHistoryService, ViewTrackingService
from apps.listings.constants.filter_constants import SAVE_SEARCH, SEARCH
from apps.listings.constants.listing_constants import LOCKED_ADDRESS_FIELDS, LOCKED_LISTING_FIELDS
from apps.listings.errors import (
    ListingFieldsLockedError,
    ListingHasReservationsError,
    ListingNotFoundError,
)
from apps.listings.filters import ListingFilter
from apps.listings.models import Listing
from apps.listings.repositories import ListingRepository
from apps.users.models import User


class ListingService:
    def __init__(self, repository: ListingRepository | None = None) -> None:
        self.repository = repository or ListingRepository()

    def search_public(
        self, filters: dict[str, Any], user: User | AnonymousUser, is_first_page: bool
    ) -> QuerySet[Listing]:
        """Public search. A keyword search is saved to the search history once,
        on its first page, so paging through results doesn't count it again;
        save_search=false skips it (the same search repeated with new filters)."""
        if is_first_page and filters.get(SEARCH) and filters.get(SAVE_SEARCH, True):
            SearchHistoryService().record(filters[SEARCH], user)
        return self.list_public(filters)

    def list_public(self, filters: dict[str, Any] | None = None) -> QuerySet[Listing]:
        """Listings everyone can see (active only), searched, filtered and ordered."""
        return ListingFilter().apply(self.repository.active(), filters or {})

    def list_for_owner(self, owner: User) -> QuerySet[Listing]:
        """All listings of the owner, including hidden ones."""
        return self.repository.by_owner(owner)

    def get_visible(
        self, pk: int, user: User | AnonymousUser, with_photos: bool = False
    ) -> Listing:
        """Active listings are visible to everyone, inactive ones only to the owner."""
        listing = self.repository.get_by_id(pk, with_photos=with_photos)
        if listing is None:
            raise ListingNotFoundError()
        if not listing.is_active and listing.owner_id != user.pk:
            raise ListingNotFoundError()
        return listing

    def view(self, pk: int, user: User | AnonymousUser) -> Listing:
        """Open a listing's detail page: visibility check + view recorded."""
        listing = self.get_visible(pk, user, with_photos=True)
        ViewTrackingService().record_view(listing, user)
        return listing

    def create(self, owner: User, data: dict[str, Any]) -> Listing:
        fields = dict(data)
        address_fields = fields.pop("address")
        # Listing and address are saved together or not at all.
        with transaction.atomic():
            return self.repository.create(owner, fields, address_fields)

    def update(self, listing: Listing, data: dict[str, Any]) -> Listing:
        fields = dict(data)
        address_fields = fields.pop("address", {})
        if self._changes_locked_fields(listing, fields, address_fields) and self.is_locked(listing):
            raise ListingFieldsLockedError()
        with transaction.atomic():
            return self.repository.update(listing, fields, address_fields)

    def is_locked(self, listing: Listing) -> bool:
        """Address, property type and rooms are fixed once the listing has
        bookings or reviews: they must keep describing the same place."""
        return self.repository.has_bookings_or_reviews(listing)

    @staticmethod
    def _changes_locked_fields(
        listing: Listing, fields: dict[str, Any], address_fields: dict[str, Any]
    ) -> bool:
        # Sending the current value is not a change (clients often send the whole form).
        return any(
            name in fields and fields[name] != getattr(listing, name)
            for name in LOCKED_LISTING_FIELDS
        ) or any(
            name in address_fields and address_fields[name] != getattr(listing.address, name)
            for name in LOCKED_ADDRESS_FIELDS
        )

    def set_availability(self, listing: Listing, is_active: bool) -> Listing:
        return self.repository.set_active(listing, is_active)

    def delete(self, listing: Listing) -> None:
        """Only listings that were never booked can be deleted (bookings and
        reviews must keep their listing). Booked listings are hidden instead."""
        if self.repository.has_reservations(listing):
            raise ListingHasReservationsError()
        try:
            self.repository.delete(listing)
        except ProtectedError as exc:  # a booking was created in the meantime
            raise ListingHasReservationsError() from exc
