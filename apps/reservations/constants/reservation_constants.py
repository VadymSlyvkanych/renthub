from decimal import Decimal

from apps.reservations.choices import ReservationStatus

S = ReservationStatus

# Reservations in these statuses do not block dates for new bookings.
NON_BLOCKING_STATUSES = (S.CANCELED, S.REJECTED)
# Statuses of a booking that is still "in play" (also used for the active list).
BLOCKING_STATUSES = (S.PENDING, S.CONFIRMED, S.CHECKED_IN)

TOTAL_PRICE_MAX_DIGITS = 12
TOTAL_PRICE_DECIMAL_PLACES = 2
MIN_AMOUNT = Decimal("0.01")

# Longest stay that can be booked at once. Also keeps total_price within its
# 12 digits: the highest listing price (99,999,999.99) x 90 nights still fits.
MAX_NIGHTS = 90

# A renter can cancel no later than this many days before check-in.
CANCELLATION_DEADLINE_DAYS = 2

# Status state machine: current status -> statuses it may change to.
RENTER_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.CANCELED},
    S.CONFIRMED: {S.CANCELED},
}
LESSOR_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.CONFIRMED, S.REJECTED},
    S.CONFIRMED: {S.CHECKED_IN},
}

# Order of the lessor's incoming list: what needs action comes first.
INCOMING_STATUS_ORDER = [S.PENDING, S.CONFIRMED, S.REJECTED, S.CHECKED_IN, S.CANCELED]

# ?state= for the renter's own list
STATE_ACTIVE = "active"
STATE_COMPLETED = "completed"
STATE_CHOICES = [STATE_ACTIVE, STATE_COMPLETED]
