"""Listing photos: upload limits and how they are stored."""

PHOTO_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per uploaded file
PHOTO_MAX_PER_LISTING = 10
# Only real images of these formats are accepted (checked by Pillow, not by
# the file name or the Content-Type the client claims).
PHOTO_ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
# Larger pictures are refused before decoding (protection against
# "decompression bombs": a small file that unpacks into gigabytes).
PHOTO_MAX_PIXELS = 40_000_000
# Stored size: the longer side is reduced to this, saved as JPEG.
PHOTO_MAX_SIDE = 1600
PHOTO_JPEG_QUALITY = 85
PHOTO_UPLOAD_DIR = "listings"
