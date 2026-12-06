from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.common.errors import AppError
from apps.reservations.choices import ReservationStatus
from apps.reservations.models import Reservation
from apps.reservations.services import ReservationService
from apps.users.choices import RoleChoices


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    """Bookings are created by renters through the API (dates, overlap check
    under a row lock, price snapshot). Here they can be viewed, and the status
    is changed only by the actions below, which go through ReservationService:
    the same state machine and date rules as in the API."""

    list_display = (
        "id",
        "listing",
        "user",
        "start_date",
        "end_date",
        "status",
        "canceled_by",
        "total_price",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("listing__title", "user__email")
    list_select_related = ("listing", "user")
    readonly_fields = (
        "listing",
        "user",
        "start_date",
        "end_date",
        "status",
        "canceled_by",
        "price_per_night",
        "total_price",
        "created_at",
        "updated_at",
    )
    date_hierarchy = "start_date"
    actions = ("confirm", "reject", "check_in", "cancel_as_owner", "cancel_as_renter")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def _change_status(
        self,
        request: HttpRequest,
        queryset: QuerySet[Reservation],
        new_status: str,
        role: str = RoleChoices.LESSOR,
    ) -> None:
        service = ReservationService()
        changed = 0
        for reservation in queryset:
            try:
                service.change_status_on_behalf(reservation.pk, new_status, role)
                changed += 1
            except AppError as error:
                self.message_user(request, f"#{reservation.pk}: {error.detail}", messages.ERROR)
        if changed:
            self.message_user(request, f"{changed} reservation(s) → {new_status}.")

    @admin.action(description="Confirm (as the listing owner)")
    def confirm(self, request: HttpRequest, queryset: QuerySet[Reservation]) -> None:
        self._change_status(request, queryset, ReservationStatus.CONFIRMED)

    @admin.action(description="Reject (as the listing owner)")
    def reject(self, request: HttpRequest, queryset: QuerySet[Reservation]) -> None:
        self._change_status(request, queryset, ReservationStatus.REJECTED)

    @admin.action(description="Check in (as the listing owner)")
    def check_in(self, request: HttpRequest, queryset: QuerySet[Reservation]) -> None:
        self._change_status(request, queryset, ReservationStatus.CHECKED_IN)

    @admin.action(description="Cancel (as the listing owner)")
    def cancel_as_owner(self, request: HttpRequest, queryset: QuerySet[Reservation]) -> None:
        self._change_status(request, queryset, ReservationStatus.CANCELED)

    @admin.action(description="Cancel (as the renter)")
    def cancel_as_renter(self, request: HttpRequest, queryset: QuerySet[Reservation]) -> None:
        self._change_status(request, queryset, ReservationStatus.CANCELED, RoleChoices.RENTER)
