from apps.common.errors import BadRequestError, ConflictError, NotFoundError


class ListingNotFoundError(NotFoundError):
    # Also used for inactive listings of other users: their existence is not revealed.
    code = "LISTING_NOT_FOUND"
    default_detail = "Listing not found."


class ListingHasReservationsError(ConflictError):
    code = "LISTING_HAS_RESERVATIONS"
    default_detail = (
        "The listing has reservations and cannot be deleted. "
        'Hide it instead: PATCH /listings/{id}/availability/ {"is_active": false}.'
    )


class ListingFieldsLockedError(ConflictError):
    code = "LISTING_FIELDS_LOCKED"
    default_detail = (
        "The listing has bookings or reviews: its address, property type and rooms "
        "can't be changed. Create a new listing for a different place."
    )


class InvalidPhotoError(BadRequestError):
    code = "INVALID_PHOTO"
    default_detail = "The file is not a JPEG, PNG or WebP image."


class PhotoTooLargeError(BadRequestError):
    code = "PHOTO_TOO_LARGE"
    default_detail = "A photo can be at most 5 MB."


class TooManyPhotosError(ConflictError):
    code = "TOO_MANY_PHOTOS"
    default_detail = "A listing can have at most 10 photos."


class PhotoNotFoundError(NotFoundError):
    code = "PHOTO_NOT_FOUND"
    default_detail = "Photo not found."


class InvalidPhotoOrderError(BadRequestError):
    code = "INVALID_PHOTO_ORDER"
    default_detail = "photo_ids must list every photo of the listing exactly once."
