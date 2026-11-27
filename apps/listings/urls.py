from django.urls import URLPattern, URLResolver, path

from apps.listings.controllers import (
    ListingAvailabilityController,
    ListingDetailController,
    ListingListCreateController,
    MyListingsController,
)

app_name = "listings"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", ListingListCreateController.as_view(), name="list"),
    path("my/", MyListingsController.as_view(), name="my"),
    path("<int:pk>/", ListingDetailController.as_view(), name="detail"),
    path(
        "<int:pk>/availability/",
        ListingAvailabilityController.as_view(),
        name="availability",
    ),
]
