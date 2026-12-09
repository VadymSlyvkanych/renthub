from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower
from django.db.models.lookups import Exact

from apps.common.db_functions import Hex
from apps.users.constants import GROUP_TO_ROLE, ROLE_TO_GROUP
from apps.users.models.managers import UserManager


class User(AbstractUser):
    """Custom user: logs in with email or username (EmailOrUsernameBackend).

    Roles (RENTER / LESSOR) are Django auth groups, so one user can have
    both roles and roles can be managed in the admin.
    """

    email = models.EmailField(unique=True)

    # username comes from AbstractUser (unique, required). The email is the
    # main identifier (createsuperuser, admin login label); the username works
    # for logging in too and is the name shown to other users.
    USERNAME_FIELD = "email"
    # Nothing else is asked by createsuperuser: the username is made from the email.
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        db_table = "users"
        ordering = ["id"]
        constraints = [
            # The DB itself guarantees one account per email, whatever the case:
            # 1) only lowercase emails can be stored (also blocks update()/bulk_create()
            #    and raw SQL that bypass save()). Compared byte by byte via HEX():
            #    a plain email = LOWER(email) is always true in MySQL, whose
            #    default collation (utf8mb4_0900_ai_ci) ignores case.
            models.CheckConstraint(
                condition=Exact(Hex("email"), Hex(Lower("email"))),
                name="user_email_lowercase",
            ),
            # 2) uniqueness ignoring case (a plain unique index is case-sensitive
            #    in SQLite/PostgreSQL; MySQL depends on the collation).
            models.UniqueConstraint(Lower("email"), name="user_email_unique_ci"),
            # Usernames are unique ignoring case: MySQL compares strings without
            # case anyway, SQLite doesn't; this makes both behave the same
            # ("Anna" and "anna" can't be two users).
            models.UniqueConstraint(Lower("username"), name="user_username_unique_ci"),
        ]

    @property
    def roles(self) -> list[str]:
        """Role values (e.g. ["RENTER"]) derived from the user's groups."""
        # groups.all() (not values_list) so prefetch_related("groups") is used.
        names = (group.name for group in self.groups.all())
        return sorted(str(GROUP_TO_ROLE[name]) for name in names if name in GROUP_TO_ROLE)

    def has_role(self, role: str) -> bool:
        group_name = ROLE_TO_GROUP[role]
        return any(group.name == group_name for group in self.groups.all())

    def clean_fields(self, exclude=None) -> None:
        # First step of full_clean() (admin forms): normalize before the email
        # format and the DB constraints are validated, so " Anna@Example.com"
        # is accepted and stored lowercase instead of being rejected.
        self.email = UserManager.normalize_email(self.email)
        self._normalize_or_generate_username()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs) -> None:
        # Covers every write path (admin, updates), not only create_user().
        self.email = UserManager.normalize_email(self.email)
        self._normalize_or_generate_username()
        super().save(*args, **kwargs)

    def _normalize_or_generate_username(self) -> None:
        # An empty one (admin form, create() without it) is made from the
        # email, so every write path gets a username.
        self.username = (self.username or "").strip()
        if not self.username and self.email:
            self.username = User.objects.generate_username(self.email)

    def __str__(self) -> str:
        return self.email
