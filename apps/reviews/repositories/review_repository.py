from django.db.models import QuerySet

from apps.reservations.models import Reservation
from apps.reviews.models import Review


class ReviewRepository:
    """Database access for reviews. Receives already validated data only."""

    def exists_for_reservation(self, reservation_id: int) -> bool:
        return Review.objects.filter(reservation_id=reservation_id).exists()

    def create(self, reservation: Reservation, rating: int, comment: str) -> Review:
        return Review.objects.create(
            reservation=reservation,
            listing_id=reservation.listing_id,
            user_id=reservation.user_id,
            rating=rating,
            comment=comment,
        )

    def for_listing(self, listing_id: int) -> QuerySet[Review]:
        return Review.objects.select_related("user").filter(listing_id=listing_id)
