from django.urls import URLPattern, URLResolver, path

from apps.users.controllers import RegisterController

app_name = "users"

urlpatterns: list[URLPattern | URLResolver] = [
    path("register/", RegisterController.as_view(), name="register"),
]
