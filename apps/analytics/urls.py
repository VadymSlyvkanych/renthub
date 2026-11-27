from django.urls import URLPattern, URLResolver, path

from apps.analytics.controllers import (
    MySearchesController,
    PopularListingsController,
    PopularSearchesController,
)

app_name = "analytics"

urlpatterns: list[URLPattern | URLResolver] = [
    path("popular-listings/", PopularListingsController.as_view(), name="popular-listings"),
    path("popular-searches/", PopularSearchesController.as_view(), name="popular-searches"),
    path("my-searches/", MySearchesController.as_view(), name="my-searches"),
]
