from django.contrib import admin

from apps.reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "user", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("listing__title", "user__email", "comment")
    list_select_related = ("listing", "user")
    raw_id_fields = ("reservation", "listing", "user")
    readonly_fields = ("created_at",)
