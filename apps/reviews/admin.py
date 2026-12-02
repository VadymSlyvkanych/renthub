from django.contrib import admin
from django.http import HttpRequest

from apps.reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "user", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("listing__title", "user__email", "comment")
    list_select_related = ("listing", "user")
    raw_id_fields = ("reservation",)
    # listing and user are taken from the reservation (Review.clean()),
    # never picked by hand.
    readonly_fields = ("listing", "user", "created_at")

    def get_readonly_fields(self, request: HttpRequest, obj: Review | None = None) -> tuple:
        if obj is not None:  # a saved review stays attached to its reservation
            return (*self.readonly_fields, "reservation")
        return self.readonly_fields
