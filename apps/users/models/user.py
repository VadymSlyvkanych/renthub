from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.users.choices import RoleChoices
from apps.users.models.managers import UserManager


class User(AbstractUser):
    """Custom user: logs in with email, has a RENTER/LESSOR role."""

    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=10,
        choices=RoleChoices.choices,
        default=RoleChoices.RENTER,
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    objects = UserManager()

    class Meta:
        db_table = "users"
        ordering = ["id"]

    def save(self, *args, **kwargs) -> None:
        # Covers every write path (admin, updates), not only create_user().
        self.email = UserManager.normalize_email(self.email)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.email
