from decimal import Decimal

TITLE_MAX_LENGTH = 200
DESCRIPTION_MAX_LENGTH = 5000

# What the housing *is*: fixed once the listing has bookings or reviews, so they
# keep describing the same place. Title, description, price and visibility stay
# editable (the booking keeps its own price snapshot). A different place needs
# a new listing.
LOCKED_LISTING_FIELDS = ("property_type", "rooms")
ADDRESS_FIELD = "address"  # all of its fields are locked
LOCKED_ADDRESS_FIELDS = ("federal_state", "city", "district", "street", "postal_code")
PRICE_MAX_DIGITS = 10
PRICE_DECIMAL_PLACES = 2
MIN_PRICE = Decimal("0.01")
MIN_ROOMS = 1
MAX_ROOMS = 50

CITY_MAX_LENGTH = 100
DISTRICT_MAX_LENGTH = 100
STREET_MAX_LENGTH = 255
POSTAL_CODE_LENGTH = 5
POSTAL_CODE_REGEX = r"^\d{5}$"  # German PLZ: exactly five digits
