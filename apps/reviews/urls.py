from django.urls import URLPattern, URLResolver, path

from apps.reviews.controllers import ReviewListCreateController

app_name = "reviews"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", ReviewListCreateController.as_view(), name="list"),
]
