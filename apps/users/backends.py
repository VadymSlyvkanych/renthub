from typing import Any

from django.contrib.auth.backends import ModelBackend
from django.http import HttpRequest

from apps.users.models import User

EMAIL_MARK = "@"  # usernames can't contain it (USERNAME_REGEX)


class EmailOrUsernameBackend(ModelBackend):
    """Log in with the email or the username, both case-insensitive.

    Used by authenticate() everywhere: the API login and the admin login form.
    Permissions come from ModelBackend unchanged.
    """

    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> User | None:
        login = username if username is not None else kwargs.get(User.USERNAME_FIELD)
        if not login or password is None:
            return None
        if EMAIL_MARK in login:
            lookup = {"email": User.objects.normalize_email(login)}
        else:
            lookup = {"username": User.objects.normalize_username(login)}
        user = User.objects.filter(**lookup).first()
        if user is None:
            # Hash anyway: an unknown login takes as long as a wrong password,
            # so response times don't reveal which accounts exist.
            User().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
