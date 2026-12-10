from django.urls import URLPattern, URLResolver, path

from apps.reservations.controllers import (
    BookedDatesController,
    IncomingReservationsController,
    MyReservationsController,
    ReservationCreateController,
    ReservationDetailController,
    ReservationStatusController,
)

app_name = "reservations"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", ReservationCreateController.as_view(), name="list"),
    path("my/", MyReservationsController.as_view(), name="my"),
    path("incoming/", IncomingReservationsController.as_view(), name="incoming"),
    path("booked-dates/", BookedDatesController.as_view(), name="booked-dates"),
    path("<int:pk>/", ReservationDetailController.as_view(), name="detail"),
    path("<int:pk>/status/", ReservationStatusController.as_view(), name="status"),
]
