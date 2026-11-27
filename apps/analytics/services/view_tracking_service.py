from django.contrib.auth.models import AnonymousUser

from apps.analytics.repositories import ListingViewRepository
from apps.listings.models import Listing
from apps.users.models import User


class ViewTrackingService:
    """Records listing views (ТЗ: every view of a listing by a user is stored)."""

    def __init__(self, repository: ListingViewRepository | None = None) -> None:
        self.repository = repository or ListingViewRepository()

    def record_view(self, listing: Listing, user: User | AnonymousUser) -> None:
        # The owner looking at their own listing is not a sign of popularity.
        if user.is_authenticated and user.pk == listing.owner_id:
            return
        self.repository.create(listing, user if user.is_authenticated else None)
