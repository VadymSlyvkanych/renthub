from django.contrib import admin
from django.utils.html import format_html

from apps.listings.constants.listing_constants import LOCKED_ADDRESS_FIELDS, LOCKED_LISTING_FIELDS
from apps.listings.models import Address, Listing, ListingPhoto
from apps.listings.services import ListingService
from apps.users.constants.roles import LESSOR_GROUP
from apps.users.models import User


class AddressInline(admin.StackedInline):
    model = Address
    min_num = 1  # every listing must have an address
    max_num = 1
    can_delete = False

    def get_readonly_fields(self, request, obj: Listing | None = None):
        # obj is the listing being edited (same rule as ListingService.update).
        if obj is not None and ListingService().is_locked(obj):
            return LOCKED_ADDRESS_FIELDS
        return super().get_readonly_fields(request, obj)


class ListingPhotoInline(admin.TabularInline):
    """Photos are uploaded only through the API (ListingPhotoService checks the
    file and strips GPS metadata); here they can be seen and deleted."""

    model = ListingPhoto
    extra = 0
    fields = ("preview", "position", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    @admin.display(description="Photo")
    def preview(self, photo: ListingPhoto) -> str:
        return format_html('<img src="{}" style="height:80px">', photo.image.url)


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    inlines = [AddressInline, ListingPhotoInline]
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

    def get_readonly_fields(self, request, obj: Listing | None = None):
        if obj is not None and ListingService().is_locked(obj):
            return (*self.readonly_fields, *LOCKED_LISTING_FIELDS)
        return self.readonly_fields

    @admin.display(description="City", ordering="address__city")
    def city(self, obj: Listing) -> str:
        return obj.address.city if hasattr(obj, "address") else "—"

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Only lessors can own listings.
        if db_field.name == "owner":
            kwargs["queryset"] = User.objects.filter(groups__name=LESSOR_GROUP).order_by("email")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
