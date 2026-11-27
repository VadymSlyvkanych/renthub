from apps.analytics.models import ListingView
from apps.listings.models import Listing
from apps.users.models import User


class ListingViewRepository:
    def create(self, listing: Listing, user: User | None) -> ListingView:
        return ListingView.objects.create(listing=listing, user=user)
