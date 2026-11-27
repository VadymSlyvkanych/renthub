from django.apps import AppConfig


class CommonConfig(AppConfig):
    """Shared infrastructure: errors, permissions, pagination. Has no models."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.common"
    label = "common"
