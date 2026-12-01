from apps.common.openapi import pagination_parameters
from apps.common.paginators import DefaultPagination
from apps.listings.constants.pagination_constants import LISTING_MAX_PAGE_SIZE, LISTING_PAGE_SIZE


class ListingPagination(DefaultPagination):
    """Pagination for listing lists: same ?page / ?page_size, listing page sizes."""

    page_size = LISTING_PAGE_SIZE
    max_page_size = LISTING_MAX_PAGE_SIZE


# Swagger description of ?page / ?page_size with the listing page sizes.
LISTING_PAGINATION_PARAMETERS = pagination_parameters(LISTING_PAGE_SIZE, LISTING_MAX_PAGE_SIZE)
