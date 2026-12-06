from django.core.management.base import BaseCommand

from apps.reservations.services import ReservationService


class Command(BaseCommand):
    help = (
        "Mark PENDING reservations the lessor did not answer in time as EXPIRED. "
        "Run periodically (on the server: systemd timer renthub-expire, hourly)."
    )

    def handle(self, *args, **options) -> None:
        expired = ReservationService().expire_overdue()
        self.stdout.write(f"expired: {expired}")
