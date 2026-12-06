from django.db import models


class ReservationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    REJECTED = "REJECTED", "Rejected"
    CANCELED = "CANCELED", "Canceled"
    CHECKED_IN = "CHECKED_IN", "Checked in"
    EXPIRED = "EXPIRED", "Expired"  # the lessor did not answer in time
