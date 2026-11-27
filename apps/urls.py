"""Main API router: every app is routed through here."""

from django.urls import include, path

urlpatterns = [
    path("auth/", include("apps.users.urls")),
    path("listings/", include("apps.listings.urls")),
    path("reservations/", include("apps.reservations.urls")),
    path("reviews/", include("apps.reviews.urls")),
    path("analytics/", include("apps.analytics.urls")),
]
