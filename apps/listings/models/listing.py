from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.listings.choices import PropertyType
from apps.listings.constants.listing_constants import (
    MAX_ROOMS,
    MIN_PRICE,
    MIN_ROOMS,
    PRICE_DECIMAL_PLACES,
    PRICE_MAX_DIGITS,
    TITLE_MAX_LENGTH,
)


class Listing(models.Model):
    """A housing offer published by a lessor. Price is per night."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        # A user with listings cannot be deleted (their bookings would be lost);
        # deactivate the user instead.
        on_delete=models.PROTECT,
        related_name="listings",
    )
    title = models.CharField(max_length=TITLE_MAX_LENGTH)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=PRICE_MAX_DIGITS,
        decimal_places=PRICE_DECIMAL_PLACES,
        validators=[MinValueValidator(MIN_PRICE)],
    )
    rooms = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(MIN_ROOMS), MaxValueValidator(MAX_ROOMS)],
    )
    property_type = models.CharField(max_length=20, choices=PropertyType.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "listings"
        ordering = ["-created_at", "-id"]
        # Public queries always filter is_active=True, then filter or sort by
        # price / rooms / date. With is_active as the first column the database
        # reads only the "active" part of each index, already in order.
        # (A partial index WHERE is_active would be smaller, but MySQL does not
        # support partial indexes: Django would silently skip it there.)
        indexes = [
            models.Index(fields=["is_active", "price"], name="listing_active_price_idx"),
            models.Index(fields=["is_active", "rooms"], name="listing_active_rooms_idx"),
            models.Index(fields=["is_active", "created_at"], name="listing_active_created_idx"),
            models.Index(fields=["is_active", "property_type"], name="listing_active_type_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gt=0), name="listing_price_positive"),
            models.CheckConstraint(
                condition=models.Q(rooms__gte=MIN_ROOMS, rooms__lte=MAX_ROOMS),
                name="listing_rooms_range",
            ),
        ]

    def __str__(self) -> str:
        return self.title
