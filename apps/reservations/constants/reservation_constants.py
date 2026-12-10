from decimal import Decimal

from apps.reservations.choices import ReservationStatus

S = ReservationStatus

# Statuses of a booking that is still "in play": it holds its dates for new
# bookings (canceled/rejected/expired ones free them) and shows in the active
# list. A PENDING request holds its dates only until its response deadline.
BLOCKING_STATUSES = (S.PENDING, S.CONFIRMED, S.CHECKED_IN)
# A booking the lessor accepted: the stay is reviewable from its check-out day,
# whether or not the lessor marked the check-in.
ACCEPTED_STATUSES = (S.CONFIRMED, S.CHECKED_IN)

TOTAL_PRICE_MAX_DIGITS = 12
TOTAL_PRICE_DECIMAL_PLACES = 2
MIN_AMOUNT = Decimal("0.01")

# How far ahead a stay can be booked (check-in at most this many days from today).
MAX_ADVANCE_DAYS = 365

# A PENDING request expires if the lessor does not answer within this time,
# and at the latest when its check-in day is over.
PENDING_RESPONSE_HOURS = 48

# Longest stay that can be booked at once. Also keeps total_price within its
# 12 digits: the highest listing price (99,999,999.99) x 90 nights still fits.
MAX_NIGHTS = 90

# A renter can cancel no later than this many days before check-in;
# a lessor can cancel a confirmed booking until the day before check-in.
CANCELLATION_DEADLINE_DAYS = 2

# Status state machine: current status -> statuses it may change to.
# EXPIRED is set by the system (expire_reservations), not by users.
RENTER_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.CANCELED},
    S.CONFIRMED: {S.CANCELED},
}
LESSOR_TRANSITIONS: dict[str, set[str]] = {
    S.PENDING: {S.CONFIRMED, S.REJECTED},
    S.CONFIRMED: {S.CHECKED_IN, S.CANCELED},
}

# Order of available_actions (buttons in clients): positive actions first.
ACTION_ORDER = [S.CONFIRMED, S.CHECKED_IN, S.REJECTED, S.CANCELED]

# Order of the lessor's incoming list: what needs action comes first.
INCOMING_STATUS_ORDER = [
    S.PENDING,
    S.CONFIRMED,
    S.REJECTED,
    S.CHECKED_IN,
    S.CANCELED,
    S.EXPIRED,
]

# ?state= for the renter's own list
STATE_ACTIVE = "active"
STATE_COMPLETED = "completed"
STATE_CHOICES = [STATE_ACTIVE, STATE_COMPLETED]
