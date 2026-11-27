from django.urls import URLPattern, URLResolver, path

from apps.users.controllers import (
    LoginController,
    LogoutController,
    MeController,
    RefreshController,
    RegisterController,
)

app_name = "users"

urlpatterns: list[URLPattern | URLResolver] = [
    path("register/", RegisterController.as_view(), name="register"),
    path("login/", LoginController.as_view(), name="login"),
    path("refresh/", RefreshController.as_view(), name="refresh"),
    path("logout/", LogoutController.as_view(), name="logout"),
    path("me/", MeController.as_view(), name="me"),
]
