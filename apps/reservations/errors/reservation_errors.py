from apps.common.errors import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)


class DateInPastError(BadRequestError):
    code = "DATE_IN_PAST"
    default_detail = "Reservation dates cannot be in the past."


class StartDateGreaterEndDateError(BadRequestError):
    code = "START_DATE_GREATER_END_DATE"
    default_detail = "Check-out date must be after the check-in date."


class StayTooLongError(BadRequestError):
    code = "STAY_TOO_LONG"
    default_detail = "A stay can be at most 90 nights."


class DateIsOccupiedError(ConflictError):
    code = "DATE_IS_OCCUPIED"
    default_detail = "The listing is already booked for some of these dates."


class CannotBookOwnListingError(PermissionDeniedError):
    code = "CANNOT_BOOK_OWN_LISTING"
    default_detail = "You cannot book your own listing."


class ReservationNotFoundError(NotFoundError):
    # Also returned for other users' reservations: their existence is not revealed.
    code = "RESERVATION_NOT_FOUND"
    default_detail = "Reservation not found."


class StatusNotAllowedForRoleError(PermissionDeniedError):
    code = "STATUS_NOT_ALLOWED_FOR_ROLE"
    default_detail = "Renters can only cancel; lessors can only confirm, reject or check in."


class InvalidStatusTransitionError(ConflictError):
    code = "INVALID_STATUS_TRANSITION"
    default_detail = "This status change is not allowed from the current status."


class CantBeCanceledError(BadRequestError):
    code = "CANT_BE_CANCELED"
    default_detail = "A confirmed reservation can be canceled no later than 2 days before check-in."


class CheckInTooEarlyError(BadRequestError):
    code = "CHECK_IN_TOO_EARLY"
    default_detail = "Check-in is possible from the check-in date."


class BookingTooFarAheadError(BadRequestError):
    code = "BOOKING_TOO_FAR_AHEAD"
    default_detail = "Check-in can be at most 365 days from today."


class LessorCantCancelError(BadRequestError):
    code = "LESSOR_CANT_CANCEL"
    default_detail = "A lessor can cancel a confirmed booking until the day before check-in."


class CheckInTooLateError(BadRequestError):
    code = "CHECK_IN_TOO_LATE"
    default_detail = "Check-in can be marked only during the stay, before the check-out date."


class ReservationExpiredError(ConflictError):
    code = "RESERVATION_EXPIRED"
    default_detail = "The lessor did not answer in time: the request has expired."
