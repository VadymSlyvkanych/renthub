from django.conf import settings
from django.db import models

from apps.listings.constants.filter_constants import SEARCH_MAX_LENGTH


class SearchQuery(models.Model):
    """A keyword search made in the listing list. user is NULL for anonymous visitors."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_queries",
    )
    # Normalized: lowercase, single spaces ("Balcony  Berlin" -> "balcony berlin").
    query = models.CharField(max_length=SEARCH_MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "search_queries"
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "search queries"
        indexes = [
            models.Index(fields=["query"], name="search_query_idx"),
            models.Index(fields=["user", "-created_at"], name="search_query_user_idx"),
        ]

    def __str__(self) -> str:
        return self.query
