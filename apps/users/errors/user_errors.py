from apps.common.errors import BadRequestError


class EmailAlreadyExistsError(BadRequestError):
    code = "EMAIL_ALREADY_EXISTS"
    default_detail = "A user with this email already exists."
