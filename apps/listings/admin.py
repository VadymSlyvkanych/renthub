from django.contrib import admin

from apps.listings.models import Address, Listing
from apps.users.constants.roles import LESSOR_GROUP
from apps.users.models import User


class AddressInline(admin.StackedInline):
    model = Address
    min_num = 1  # every listing must have an address
    max_num = 1
    can_delete = False


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    inlines = [AddressInline]
    list_display = (
        "id",
        "title",
        "owner",
        "city",
        "price",
        "rooms",
        "property_type",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active", "property_type", "address__federal_state")
    search_fields = ("title", "description", "address__city", "owner__email")
    list_select_related = ("owner", "address")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="City", ordering="address__city")
    def city(self, obj: Listing) -> str:
        return obj.address.city if hasattr(obj, "address") else "—"

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Only lessors can own listings.
        if db_field.name == "owner":
            kwargs["queryset"] = User.objects.filter(groups__name=LESSOR_GROUP).order_by("email")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
