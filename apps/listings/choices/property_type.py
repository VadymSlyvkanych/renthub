from django.db import models


class PropertyType(models.TextChoices):
    APARTMENT = "APARTMENT", "Apartment"
    STUDIO = "STUDIO", "Studio"
    HOUSE = "HOUSE", "House"
    ROOM = "ROOM", "Room"
