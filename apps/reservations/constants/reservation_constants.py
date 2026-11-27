from apps.reservations.choices import ReservationStatus

# Reservations in these statuses do not block dates for new bookings.
NON_BLOCKING_STATUSES = (ReservationStatus.CANCELED, ReservationStatus.REJECTED)

TOTAL_PRICE_MAX_DIGITS = 12
TOTAL_PRICE_DECIMAL_PLACES = 2
