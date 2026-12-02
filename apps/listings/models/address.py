from django.core.validators import RegexValidator
from django.db import models

from apps.common.db_constraints import choices_check
from apps.listings.choices import FederalState
from apps.listings.constants.listing_constants import (
    CITY_MAX_LENGTH,
    DISTRICT_MAX_LENGTH,
    POSTAL_CODE_LENGTH,
    POSTAL_CODE_REGEX,
    STREET_MAX_LENGTH,
)
from apps.listings.models.listing import Listing


class Address(models.Model):
    """Location of a listing in Germany. Deleted together with the listing."""

    listing = models.OneToOneField(Listing, on_delete=models.CASCADE, related_name="address")
    federal_state = models.CharField(max_length=2, choices=FederalState.choices)
    city = models.CharField(max_length=CITY_MAX_LENGTH)
    district = models.CharField(max_length=DISTRICT_MAX_LENGTH, blank=True)
    street = models.CharField(max_length=STREET_MAX_LENGTH)
    postal_code = models.CharField(
        max_length=POSTAL_CODE_LENGTH,
        validators=[RegexValidator(POSTAL_CODE_REGEX, "Postal code must be 5 digits.")],
    )

    class Meta:
        db_table = "listing_addresses"
        verbose_name_plural = "addresses"
        # No index on city: the location search is "contains" (LIKE '%berl%'),
        # which a regular B-tree index cannot speed up. federal_state is matched
        # exactly (federal_state IN (...)), so its index is used.
        indexes = [
            models.Index(fields=["federal_state"], name="address_state_idx"),
        ]
        constraints = [
            choices_check("federal_state", FederalState, name="address_federal_state_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.street}, {self.postal_code} {self.city}"
