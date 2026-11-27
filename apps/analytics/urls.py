from django.urls import URLPattern, URLResolver, path

from apps.analytics.controllers import PopularListingsController

app_name = "analytics"

urlpatterns: list[URLPattern | URLResolver] = [
    path("popular-listings/", PopularListingsController.as_view(), name="popular-listings"),
]
