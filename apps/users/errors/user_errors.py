from rest_framework import status

from apps.common.errors import AppError, BadRequestError


class EmailAlreadyExistsError(BadRequestError):
    code = "EMAIL_ALREADY_EXISTS"
    default_detail = "A user with this email already exists."


class UsernameAlreadyExistsError(BadRequestError):
    code = "USERNAME_ALREADY_EXISTS"
    default_detail = "This username is already taken."


class InvalidCredentialsError(AppError):
    # Same error for unknown email/username, wrong password and inactive user,
    # so the response does not reveal which accounts exist.
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "INVALID_CREDENTIALS"
    default_detail = "Invalid login or password."


class InvalidRefreshTokenError(BadRequestError):
    code = "INVALID_REFRESH_TOKEN"
    default_detail = "Refresh token is invalid, expired or already revoked."
