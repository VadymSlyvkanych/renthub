"""Query parameters of GET /api/v1/listings/."""

SEARCH = "search"
PRICE_MIN = "price_min"
PRICE_MAX = "price_max"
LOCATION = "location"
ROOMS_MIN = "rooms_min"
ROOMS_MAX = "rooms_max"
PROPERTY_TYPE = "property_type"
FEDERAL_STATE = "federal_state"
ORDERING = "ordering"
# false: run the search without saving the phrase to the history (the client
# repeats a search when filters change; only a search the user starts counts).
SAVE_SEARCH = "save_search"

SEARCH_MAX_LENGTH = 100
LOCATION_MAX_LENGTH = 100
LIST_SEPARATOR = ","  # ?property_type=HOUSE,STUDIO
LIST_PARAMS = (PROPERTY_TYPE, FEDERAL_STATE)  # may be repeated or comma-separated
# A search word is also compared with federal state names (Bayern, Berlin) when
# it is at least this long: shorter words ("an", "in") would hit most names.
SEARCH_STATE_NAME_MIN_LENGTH = 3

ORDER_PRICE_ASC = "price"
ORDER_PRICE_DESC = "-price"
ORDER_CREATED_ASC = "created_at"
ORDER_CREATED_DESC = "-created_at"
ORDER_VIEWS_ASC = "views_count"
ORDER_VIEWS_DESC = "-views_count"  # most viewed first (popularity)
ORDER_REVIEWS_ASC = "reviews_count"
ORDER_REVIEWS_DESC = "-reviews_count"  # most reviewed first
ORDERING_CHOICES = [
    ORDER_PRICE_ASC,
    ORDER_PRICE_DESC,
    ORDER_CREATED_ASC,
    ORDER_CREATED_DESC,
    ORDER_VIEWS_ASC,
    ORDER_VIEWS_DESC,
    ORDER_REVIEWS_ASC,
    ORDER_REVIEWS_DESC,
]
DEFAULT_ORDERING = ORDER_CREATED_DESC
