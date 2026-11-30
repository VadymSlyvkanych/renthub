from django.contrib import admin

from apps.reservations.models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "listing",
        "user",
        "start_date",
        "end_date",
        "status",
        "total_price",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("listing__title", "user__email")
    list_select_related = ("listing", "user")
    raw_id_fields = ("listing", "user")
    # Calculated at booking time: never edited by hand.
    readonly_fields = ("price_per_night", "total_price", "created_at", "updated_at")
    date_hierarchy = "start_date"
