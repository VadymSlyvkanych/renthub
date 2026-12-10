from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.db.models import QuerySet
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.listings.constants.photo_constants import (
    PHOTO_ALLOWED_FORMATS,
    PHOTO_JPEG_QUALITY,
    PHOTO_MAX_BYTES,
    PHOTO_MAX_PER_LISTING,
    PHOTO_MAX_PIXELS,
    PHOTO_MAX_SIDE,
)
from apps.listings.errors import (
    InvalidPhotoError,
    InvalidPhotoOrderError,
    PhotoNotFoundError,
    PhotoTooLargeError,
    TooManyPhotosError,
)
from apps.listings.models import Listing, ListingPhoto
from apps.listings.repositories import ListingPhotoRepository

# Background for transparent PNG/WebP areas (JPEG has no transparency).
_BACKGROUND = (255, 255, 255)


class ListingPhotoService:
    """Photos of a listing. Ownership is checked by the controller (IsOwner)."""

    def __init__(self, repository: ListingPhotoRepository | None = None) -> None:
        self.repository = repository or ListingPhotoRepository()

    def add(self, listing: Listing, upload: UploadedFile) -> ListingPhoto:
        # Decode and re-encode before taking the lock: that is the slow part.
        content = self.prepare(upload)
        with transaction.atomic():
            self.repository.lock_listing(listing.pk)
            if self.repository.count(listing) >= PHOTO_MAX_PER_LISTING:
                raise TooManyPhotosError()
            return self.repository.create(listing, content)

    def for_listing(self, listing: Listing) -> QuerySet[ListingPhoto]:
        return self.repository.for_listing(listing)

    def delete(self, listing: Listing, photo_id: int) -> None:
        photo = self.repository.get(listing, photo_id)
        if photo is None:
            raise PhotoNotFoundError()
        self.repository.delete(photo)

    def reorder(self, listing: Listing, photo_ids: list[int]) -> QuerySet[ListingPhoto]:
        """photo_ids in the new order; the first one becomes the cover."""
        photos = {photo.pk: photo for photo in self.repository.for_listing(listing)}
        if len(photo_ids) != len(set(photo_ids)) or set(photo_ids) != set(photos):
            raise InvalidPhotoOrderError()
        with transaction.atomic():
            self.repository.set_order([photos[pk] for pk in photo_ids])
        return self.repository.for_listing(listing)

    @staticmethod
    def prepare(upload: UploadedFile) -> ContentFile:
        """Check that the upload is a real, reasonably sized image and turn it
        into the stored form: upright, at most PHOTO_MAX_SIDE px, JPEG.

        Re-encoding also drops all metadata (EXIF), which in phone photos often
        contains the GPS position of the place. The name is random: the client's
        file name is never used.
        """
        if upload.size > PHOTO_MAX_BYTES:
            raise PhotoTooLargeError()
        try:
            with Image.open(upload) as source:
                if source.format not in PHOTO_ALLOWED_FORMATS:
                    raise InvalidPhotoError()
                if source.width * source.height > PHOTO_MAX_PIXELS:
                    raise InvalidPhotoError("The image has too many pixels.")
                # Shrink first, then work on the small copy: memory stays low.
                # draft() lets JPEG decode straight at 1/2, 1/4 or 1/8 size.
                source.draft("RGB", (PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))
                source.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))
                image = ImageOps.exif_transpose(source)  # phones store rotation in EXIF
                image = _flatten(image)
                buffer = BytesIO()
                image.save(buffer, "JPEG", quality=PHOTO_JPEG_QUALITY, optimize=True)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidPhotoError() from exc
        return ContentFile(buffer.getvalue(), name=f"{uuid4().hex}.jpg")


def _flatten(image: Image.Image) -> Image.Image:
    """RGB image; transparent areas become white instead of black."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, _BACKGROUND)
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")
