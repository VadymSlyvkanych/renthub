from apps.common.errors import ConflictError, NotFoundError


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
