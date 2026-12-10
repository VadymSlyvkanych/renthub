"""Real photos for demo listings (Pexels, see demo_photos/CREDITS.md).

A module name starting with "_" is not a management command. The photos go
through ListingPhotoService like real uploads, so the demo shows the real path.
"""

from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.listings.choices import PropertyType

PHOTOS_DIR = Path(__file__).resolve().parent.parent / "demo_photos"

# Which kinds of photos a listing of each type shows, in this order
# (the first one is the cover in lists).
PLANS: dict[str, list[str]] = {
    PropertyType.APARTMENT: ["living", "kitchen", "bedroom", "bath", "building"],
    PropertyType.STUDIO: ["studio", "bath", "kitchen"],
    PropertyType.HOUSE: ["house", "living", "kitchen", "bedroom"],
    PropertyType.ROOM: ["room", "kitchen", "bath"],
}


def demo_photos(property_type: str, count: int, number: int) -> list[SimpleUploadedFile]:
    """`count` photos for the `number`-th listing of this type. Taken in turn,
    so listings of one type get different covers; the same on every run."""
    plan = PLANS[property_type]
    uploads = []
    for position in range(count):
        files = sorted((PHOTOS_DIR / plan[position % len(plan)]).glob("*.jpg"))
        path = files[number % len(files)]
        uploads.append(SimpleUploadedFile(path.name, path.read_bytes(), content_type="image/jpeg"))
    return uploads
