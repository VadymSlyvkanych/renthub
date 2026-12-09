from django.apps import AppConfig


class ListingsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.listings"
    label = "listings"

    def ready(self) -> None:
        from apps.listings import signals  # noqa: F401  (connects the receivers)
