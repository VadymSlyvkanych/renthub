from apps.common.errors import BadRequestError, ConflictError, PermissionDeniedError


class DateInPastError(BadRequestError):
    code = "DATE_IN_PAST"
    default_detail = "Reservation dates cannot be in the past."


class StartDateGreaterEndDateError(BadRequestError):
    code = "START_DATE_GREATER_END_DATE"
    default_detail = "Check-out date must be after the check-in date."


class DateIsOccupiedError(ConflictError):
    code = "DATE_IS_OCCUPIED"
    default_detail = "The listing is already booked for some of these dates."


class CannotBookOwnListingError(PermissionDeniedError):
    code = "CANNOT_BOOK_OWN_LISTING"
    default_detail = "You cannot book your own listing."
