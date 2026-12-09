from django.core.files.base import ContentFile
from django.db.models import Max, QuerySet

from apps.listings.models import Listing, ListingPhoto


class ListingPhotoRepository:
    """Database access for listing photos. Receives already validated data only."""

    def lock_listing(self, listing_id: int) -> None:
        """Serialize uploads to one listing: the "at most N photos" check and
        the insert can't interleave."""
        Listing.objects.select_for_update().filter(pk=listing_id).first()

    def count(self, listing: Listing) -> int:
        return ListingPhoto.objects.filter(listing=listing).count()

    def create(self, listing: Listing, content: ContentFile) -> ListingPhoto:
        last = ListingPhoto.objects.filter(listing=listing).aggregate(last=Max("position"))
        position = 0 if last["last"] is None else last["last"] + 1
        photo = ListingPhoto(listing=listing, position=position)
        photo.image.save(content.name, content, save=False)
        photo.save()
        return photo

    def for_listing(self, listing: Listing) -> QuerySet[ListingPhoto]:
        return ListingPhoto.objects.filter(listing=listing)

    def get(self, listing: Listing, photo_id: int) -> ListingPhoto | None:
        return ListingPhoto.objects.filter(listing=listing, pk=photo_id).first()

    def delete(self, photo: ListingPhoto) -> None:
        photo.delete()

    def set_order(self, photos: list[ListingPhoto]) -> None:
        for position, photo in enumerate(photos):
            photo.position = position
        ListingPhoto.objects.bulk_update(photos, ["position"])
