from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.services import ListingService
from apps.reservations.constants.reservation_constants import ACCEPTED_STATUSES
from apps.reservations.services import ReservationService
from apps.reviews.errors import (
    OnlyGuestCanReviewError,
    ReviewAlreadyExistsError,
    StayNotAcceptedError,
    StayNotFinishedError,
)
from apps.reviews.models import Review
from apps.reviews.repositories import ReviewRepository
from apps.users.models import User


class ReviewService:
    def __init__(
        self,
        repository: ReviewRepository | None = None,
        reservation_service: ReservationService | None = None,
        listing_service: ListingService | None = None,
    ) -> None:
        self.repository = repository or ReviewRepository()
        self.reservation_service = reservation_service or ReservationService()
        self.listing_service = listing_service or ListingService()

    def create(self, user: User, reservation_id: int, rating: int, comment: str) -> Review:
        """The guest of a confirmed stay can review it from the check-out day,
        once per reservation. Whether the lessor marked the check-in does not
        matter: otherwise the lessor would decide which guests may review."""
        # Strangers get 404 (same visibility rule as for reservations).
        reservation = self.reservation_service.get_for_participant(reservation_id, user)
        if reservation.user_id != user.pk:
            raise OnlyGuestCanReviewError()
        if reservation.status not in ACCEPTED_STATUSES:
            raise StayNotAcceptedError()
        if reservation.end_date > timezone.localdate():
            raise StayNotFinishedError()
        if self.repository.exists_for_reservation(reservation.pk):
            raise ReviewAlreadyExistsError()

        try:
            with transaction.atomic():  # savepoint for the unique-constraint race
                return self.repository.create(reservation, rating, comment)
        except IntegrityError as exc:
            raise ReviewAlreadyExistsError() from exc

    def list_for_listing(self, listing_id: int, user) -> QuerySet[Review]:
        """Reviews of a listing; hidden listings are visible to the owner only."""
        listing = self.listing_service.get_visible(listing_id, user)
        return self.repository.for_listing(listing.pk)
