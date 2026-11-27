from django.conf import settings
from django.db import models

from apps.listings.models import Listing


class ListingView(models.Model):
    """One view of a listing's detail page. user is NULL for anonymous visitors."""

    # Analytics only: removed together with the listing.
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="views")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="listing_views",
    )
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "listing_views"
        ordering = ["-viewed_at", "-id"]
        indexes = [
            models.Index(fields=["listing"], name="listing_view_listing_idx"),
            models.Index(fields=["user", "-viewed_at"], name="listing_view_user_idx"),
        ]

    def __str__(self) -> str:
        return f"listing {self.listing_id} viewed by {self.user_id or 'anonymous'}"
