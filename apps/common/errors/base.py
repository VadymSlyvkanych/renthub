from typing import Any

from rest_framework import status

from apps.common.constants import error_codes


class AppError(Exception):
    """Base class for domain errors.

    Subclass it in an app's `errors/` package and set `code`, `status_code`
    and `default_detail`. The global exception handler turns it into
    `{"error": code, "detail": detail}` with the given HTTP status.
    """

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = error_codes.APP_ERROR
    default_detail: str = "Application error."

    def __init__(self, detail: Any = None) -> None:
        self.detail = detail if detail is not None else self.default_detail
        super().__init__(self.detail)


class BadRequestError(AppError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = error_codes.BAD_REQUEST
    default_detail = "Bad request."


class PermissionDeniedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = error_codes.PERMISSION_DENIED
    default_detail = "You do not have permission to perform this action."


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = error_codes.NOT_FOUND
    default_detail = "Not found."


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = error_codes.CONFLICT
    default_detail = "Conflict with the current state of the resource."
