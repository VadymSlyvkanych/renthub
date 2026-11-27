from django.contrib import admin

from apps.analytics.models import ListingView, SearchQuery


@admin.register(ListingView)
class ListingViewAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "user", "viewed_at")
    list_select_related = ("listing", "user")
    search_fields = ("listing__title", "user__email")
    date_hierarchy = "viewed_at"

    # Analytics data: read-only in the admin.
    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False


@admin.register(SearchQuery)
class SearchQueryAdmin(admin.ModelAdmin):
    list_display = ("id", "query", "user", "created_at")
    list_select_related = ("user",)
    search_fields = ("query", "user__email")
    date_hierarchy = "created_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
