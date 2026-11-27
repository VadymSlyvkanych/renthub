from django.db import models


class RoleChoices(models.TextChoices):
    RENTER = "RENTER", "Renter"
    LESSOR = "LESSOR", "Lessor"
