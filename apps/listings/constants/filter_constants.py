"""Query parameters of GET /api/v1/listings/."""

SEARCH = "search"
PRICE_MIN = "price_min"
PRICE_MAX = "price_max"
LOCATION = "location"
ROOMS_MIN = "rooms_min"
ROOMS_MAX = "rooms_max"
PROPERTY_TYPE = "property_type"
ORDERING = "ordering"

SEARCH_MAX_LENGTH = 100
LOCATION_MAX_LENGTH = 100
LIST_SEPARATOR = ","  # ?property_type=HOUSE,STUDIO

ORDER_PRICE_ASC = "price"
ORDER_PRICE_DESC = "-price"
ORDER_CREATED_ASC = "created_at"
ORDER_CREATED_DESC = "-created_at"
ORDERING_CHOICES = [ORDER_PRICE_ASC, ORDER_PRICE_DESC, ORDER_CREATED_ASC, ORDER_CREATED_DESC]
DEFAULT_ORDERING = ORDER_CREATED_DESC
