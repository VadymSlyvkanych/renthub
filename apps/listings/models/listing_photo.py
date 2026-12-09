from django.db import models

from apps.listings.constants.photo_constants import PHOTO_UPLOAD_DIR
from apps.listings.models.listing import Listing


def photo_upload_path(instance: "ListingPhoto", filename: str) -> str:
    # The file name is already random (ListingPhotoService), grouped per listing.
    return f"{PHOTO_UPLOAD_DIR}/{instance.listing_id}/{filename}"


class ListingPhoto(models.Model):
    """A photo of a listing. The file is deleted together with the row
    (apps.listings.signals), also when the listing itself is deleted."""

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=photo_upload_path, max_length=255)
    # Display order: 0 is the cover shown in lists.
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "listing_photos"
        ordering = ["position", "id"]
        indexes = [models.Index(fields=["listing", "position"], name="photo_listing_position_idx")]

    def __str__(self) -> str:
        return f"Photo {self.pk} of listing {self.listing_id}"
