from typing import Any

from django.db.models import Avg, Count, Exists, IntegerField, OuterRef, QuerySet, Subquery
from django.db.models.functions import Coalesce

from apps.analytics.models import ListingView
from apps.listings.models import Address, Listing, ListingPhoto
from apps.reservations.choices import ReservationStatus
from apps.reservations.models import Reservation
from apps.reviews.models import Review
from apps.users.models import User

# Bookings that never took place: they don't fix what the listing is.
FREED_STATUSES = (ReservationStatus.CANCELED, ReservationStatus.REJECTED, ReservationStatus.EXPIRED)


class ListingRepository:
    """Database access for listings. Receives already validated data only."""

    def _base_queryset(self) -> QuerySet[Listing]:
        return Listing.objects.select_related("owner", "address").annotate(
            avg_rating=self._stat(Review, Avg("rating")),
            reviews_count=self._count(Review),
            views_count=self._count(ListingView),
            # First photo for list cards: one subquery, no extra query per listing.
            cover_image=Subquery(
                ListingPhoto.objects.filter(listing=OuterRef("pk"))
                .order_by("position", "id")
                .values("image")[:1]
            ),
        )

    @staticmethod
    def _stat(model, aggregate) -> Subquery:
        """Aggregate over rows of `model` that belong to the listing.

        A correlated subquery instead of a JOIN: joining reviews AND views would
        multiply rows (2 reviews x 3 views = 6) and break counts and averages.
        """
        rows = (
            model.objects.filter(listing=OuterRef("pk"))
            .order_by()
            .values("listing")
            .annotate(value=aggregate)
            .values("value")
        )
        return Subquery(rows[:1])

    @classmethod
    def _count(cls, model) -> Coalesce:
        return Coalesce(cls._stat(model, Count("id")), 0, output_field=IntegerField())

    def active(self) -> QuerySet[Listing]:
        return self._base_queryset().filter(is_active=True)

    def by_owner(self, owner: User) -> QuerySet[Listing]:
        return self._base_queryset().filter(owner=owner)

    def get_by_id(self, pk: int, with_photos: bool = False) -> Listing | None:
        # has_bookings / has_reviews: whether address, type and rooms are locked
        # (shown to the owner's edit form). EXISTS in the same query.
        queryset = self._base_queryset().annotate(
            has_bookings=Exists(
                Reservation.objects.filter(listing=OuterRef("pk")).exclude(
                    status__in=FREED_STATUSES
                )
            ),
            has_reviews=Exists(Review.objects.filter(listing=OuterRef("pk"))),
        )
        if with_photos:  # the detail page: one extra query for all photos
            queryset = queryset.prefetch_related("photos")
        return queryset.filter(pk=pk).first()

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

    def has_bookings_or_reviews(self, listing: Listing) -> bool:
        """Any booking still in play or in the past (not canceled, rejected or
        expired), or any review."""
        return (
            listing.reservations.exclude(status__in=FREED_STATUSES).exists()
            or listing.reviews.exists()
        )

    def delete(self, listing: Listing) -> None:
        listing.delete()
