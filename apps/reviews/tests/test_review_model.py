"""Rules that also hold outside ReviewService: database checks, clean(), admin."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.reservations.choices import ReservationStatus as S
from apps.reviews.constants.review_constants import COMMENT_MAX_LENGTH
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db

ADD_URL = reverse("admin:reviews_review_add")


@pytest.fixture
def finished_stay(reservation_factory):
    return reservation_factory(start=-4, nights=3, status=S.CHECKED_IN)


@pytest.fixture
def admin_client_(client, user_factory):
    client.force_login(user_factory(is_staff=True, is_superuser=True))
    return client


def test_db_rejects_too_long_comment(finished_stay):
    with pytest.raises(IntegrityError), transaction.atomic():
        Review.objects.create(
            reservation=finished_stay,
            listing=finished_stay.listing,
            user=finished_stay.user,
            rating=5,
            comment="x" * (COMMENT_MAX_LENGTH + 1),
        )


def test_clean_rejects_too_long_comment(finished_stay):
    review = Review(reservation=finished_stay, rating=5, comment="x" * (COMMENT_MAX_LENGTH + 1))

    with pytest.raises(ValidationError) as exc_info:
        review.full_clean()

    assert "comment" in exc_info.value.message_dict


def test_clean_fills_listing_and_user_from_reservation(finished_stay):
    review = Review(reservation=finished_stay, rating=4, comment="ok")

    review.full_clean()

    assert review.listing_id == finished_stay.listing_id
    assert review.user_id == finished_stay.user_id


def test_clean_rejects_other_listing(finished_stay, listing_factory):
    review = Review(
        reservation=finished_stay,
        listing=listing_factory(),
        user=finished_stay.user,
        rating=4,
        comment="ok",
    )

    with pytest.raises(ValidationError, match="Listing and author"):
        review.full_clean()


@pytest.mark.parametrize(
    ("start", "status", "message"),
    [
        (-4, S.CONFIRMED, "CHECKED_IN"),
        (-1, S.CHECKED_IN, "check-out date"),  # stay ends in two days
    ],
)
def test_clean_applies_review_rules(reservation_factory, start, status, message):
    reservation = reservation_factory(start=start, nights=3, status=status)
    review = Review(reservation=reservation, rating=4, comment="ok")

    with pytest.raises(ValidationError, match=message):
        review.full_clean()


def test_admin_takes_listing_and_user_from_reservation(admin_client_, finished_stay):
    response = admin_client_.post(
        ADD_URL, {"reservation": finished_stay.pk, "rating": 5, "comment": "Nice"}
    )

    assert response.status_code == 302, response.context["adminform"].form.errors
    review = Review.objects.get()
    assert (review.listing, review.user) == (finished_stay.listing, finished_stay.user)


def test_admin_rejects_review_of_stay_without_check_in(admin_client_, reservation_factory):
    reservation = reservation_factory(start=-4, nights=3, status=S.CONFIRMED)

    response = admin_client_.post(
        ADD_URL, {"reservation": reservation.pk, "rating": 5, "comment": "Nice"}
    )

    assert response.status_code == 200
    assert not Review.objects.exists()


def test_admin_cannot_move_review_to_another_reservation(admin_client_, finished_stay):
    review = Review.objects.create(
        reservation=finished_stay,
        listing=finished_stay.listing,
        user=finished_stay.user,
        rating=5,
        comment="ok",
    )
    url = reverse("admin:reviews_review_change", args=[review.pk])

    form_fields = admin_client_.get(url).context["adminform"].form.fields

    assert "reservation" not in form_fields
    assert "listing" not in form_fields
