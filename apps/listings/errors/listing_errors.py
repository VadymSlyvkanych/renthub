from apps.common.errors import NotFoundError


class ListingNotFoundError(NotFoundError):
    # Also used for inactive listings of other users: their existence is not revealed.
    code = "LISTING_NOT_FOUND"
    default_detail = "Listing not found."
