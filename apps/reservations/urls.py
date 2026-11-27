from django.urls import URLPattern, URLResolver, path

from apps.reservations.controllers import ReservationCreateController

app_name = "reservations"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", ReservationCreateController.as_view(), name="list"),
]
