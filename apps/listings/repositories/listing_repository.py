from typing import Any

from django.db.models import QuerySet

from apps.listings.models import Address, Listing
from apps.users.models import User


class ListingRepository:
    """Database access for listings. Receives already validated data only."""

    def _base_queryset(self) -> QuerySet[Listing]:
        return Listing.objects.select_related("owner", "address")

    def active(self) -> QuerySet[Listing]:
        return self._base_queryset().filter(is_active=True)

    def by_owner(self, owner: User) -> QuerySet[Listing]:
        return self._base_queryset().filter(owner=owner)

    def get_by_id(self, pk: int) -> Listing | None:
        return self._base_queryset().filter(pk=pk).first()

    def create(
        self, owner: User, listing_fields: dict[str, Any], address_fields: dict[str, Any]
    ) -> Listing:
        listing = Listing.objects.create(owner=owner, **listing_fields)
        Address.objects.create(listing=listing, **address_fields)
        return listing

    def update(
        self, listing: Listing, listing_fields: dict[str, Any], address_fields: dict[str, Any]
    ) -> Listing:
        if listing_fields:
            for name, value in listing_fields.items():
                setattr(listing, name, value)
            listing.save(update_fields=[*listing_fields, "updated_at"])
        if address_fields:
            address = listing.address
            for name, value in address_fields.items():
                setattr(address, name, value)
            address.save(update_fields=list(address_fields))
        return listing

    def set_active(self, listing: Listing, is_active: bool) -> Listing:
        listing.is_active = is_active
        listing.save(update_fields=["is_active", "updated_at"])
        return listing

    def has_reservations(self, listing: Listing) -> bool:
        # Reverse relation: no import of the reservations app needed.
        return listing.reservations.exists()

    def delete(self, listing: Listing) -> None:
        listing.delete()
