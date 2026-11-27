from apps.common.errors import BadRequestError, PermissionDeniedError


class RateNotCheckedInError(BadRequestError):
    code = "RATE_NOT_CHECKED_IN"
    default_detail = "Only stays with status CHECKED_IN can be reviewed."


class StayNotFinishedError(BadRequestError):
    code = "STAY_NOT_FINISHED"
    default_detail = "A stay can be reviewed from its check-out date."


class ReviewAlreadyExistsError(BadRequestError):
    code = "REVIEW_ALREADY_EXISTS"
    default_detail = "This reservation has already been reviewed."


class OnlyGuestCanReviewError(PermissionDeniedError):
    code = "ONLY_GUEST_CAN_REVIEW"
    default_detail = "Only the guest of this reservation can review it."
