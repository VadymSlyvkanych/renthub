import pytest
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status as http

from apps.common.constants import error_codes
from apps.reservations.choices import ReservationStatus as S
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db

URL = reverse("reviews:list")


@pytest.fixture
def finished_stay(reservation_factory):
    """CHECKED_IN reservation whose check-out was yesterday."""
    return reservation_factory(start=-4, nights=3, status=S.CHECKED_IN)


def _review(client, reservation_id, rating=5, comment="Great place!"):
    return client.post(
        URL, {"reservation_id": reservation_id, "rating": rating, "comment": comment}
    )


# ---------- create: success ----------


def test_guest_reviews_finished_stay(finished_stay, auth_client_factory):
    response = _review(auth_client_factory(finished_stay.user), finished_stay.id, rating=4)

    assert response.status_code == http.HTTP_201_CREATED
    assert response.data["rating"] == 4
    assert response.data["listing_id"] == finished_stay.listing_id
    assert response.data["author"]["id"] == finished_stay.user_id
    review = Review.objects.get()
    assert review.listing_id == finished_stay.listing_id
    assert review.reservation_id == finished_stay.id


def test_review_allowed_on_check_out_day(reservation_factory, auth_client_factory):
    reservation = reservation_factory(start=-2, nights=2, status=S.CHECKED_IN)  # check-out today

    response = _review(auth_client_factory(reservation.user), reservation.id)

    assert response.status_code == http.HTTP_201_CREATED


# ---------- create: business rules ----------


@pytest.mark.parametrize("not_accepted", [S.PENDING, S.CANCELED, S.REJECTED, S.EXPIRED])
def test_only_confirmed_stays_can_be_reviewed(
    reservation_factory, auth_client_factory, not_accepted
):
    reservation = reservation_factory(start=-4, nights=3, status=not_accepted)

    response = _review(auth_client_factory(reservation.user), reservation.id)

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "STAY_NOT_ACCEPTED"


def test_guest_reviews_even_if_lessor_did_not_mark_check_in(
    reservation_factory, auth_client_factory
):
    """The lessor must not decide who can review by not marking the check-in."""
    reservation = reservation_factory(start=-4, nights=3, status=S.CONFIRMED)

    response = _review(auth_client_factory(reservation.user), reservation.id)

    assert response.status_code == http.HTTP_201_CREATED, response.data


def test_cannot_review_before_check_out(reservation_factory, auth_client_factory):
    current = reservation_factory(start=-1, nights=3, status=S.CHECKED_IN)

    response = _review(auth_client_factory(current.user), current.id)

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "STAY_NOT_FINISHED"


def test_second_review_is_rejected(finished_stay, auth_client_factory):
    client = auth_client_factory(finished_stay.user)
    _review(client, finished_stay.id)

    response = _review(client, finished_stay.id, rating=1, comment="Changed my mind")

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "REVIEW_ALREADY_EXISTS"
    assert Review.objects.count() == 1


def test_db_allows_one_review_per_reservation(finished_stay):
    Review.objects.create(
        reservation=finished_stay,
        listing=finished_stay.listing,
        user=finished_stay.user,
        rating=5,
        comment="x",
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Review.objects.create(
            reservation=finished_stay,
            listing=finished_stay.listing,
            user=finished_stay.user,
            rating=1,
            comment="y",
        )


# ---------- create: who ----------


def test_stranger_gets_404(finished_stay, renter, auth_client_factory):
    response = _review(auth_client_factory(renter), finished_stay.id)

    assert response.status_code == http.HTTP_404_NOT_FOUND
    assert response.data["error"] == "RESERVATION_NOT_FOUND"


def test_listing_owner_cannot_review_own_listing(finished_stay, auth_client_factory):
    owner = finished_stay.listing.owner
    owner.groups.add(Group.objects.get(name="Renter"))  # even with the renter role

    response = _review(auth_client_factory(owner), finished_stay.id)

    assert response.status_code == http.HTTP_403_FORBIDDEN
    assert response.data["error"] == "ONLY_GUEST_CAN_REVIEW"


def test_lessor_without_renter_role_is_forbidden(finished_stay, lessor, auth_client_factory):
    response = _review(auth_client_factory(lessor), finished_stay.id)

    assert response.status_code == http.HTTP_403_FORBIDDEN
    assert response.data["error"] == error_codes.PERMISSION_DENIED


def test_anonymous_gets_401(api_client, finished_stay):
    assert _review(api_client, finished_stay.id).status_code == http.HTTP_401_UNAUTHORIZED


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"rating": 0}, "rating"),
        ({"rating": 6}, "rating"),
        ({"rating": "five"}, "rating"),
        ({"comment": ""}, "comment"),
        ({"comment": "x" * 2001}, "comment"),
        ({"reservation_id": None}, "reservation_id"),
    ],
)
def test_validation(finished_stay, auth_client_factory, overrides, field):
    payload = {"reservation_id": finished_stay.id, "rating": 5, "comment": "ok", **overrides}

    response = auth_client_factory(finished_stay.user).post(URL, payload)

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert field in response.data["detail"]


# ---------- list ----------


@pytest.fixture
def make_review(reservation_factory):
    def make(listing, rating, comment="ok"):
        reservation = reservation_factory(listing=listing, start=-10, nights=2, status=S.CHECKED_IN)
        return Review.objects.create(
            reservation=reservation,
            listing=listing,
            user=reservation.user,
            rating=rating,
            comment=comment,
        )

    return make


def test_list_reviews_of_listing_newest_first(api_client, listing_factory, make_review):
    listing = listing_factory()
    first = make_review(listing, 5)
    second = make_review(listing, 3)
    make_review(listing_factory(), 1)  # another listing

    response = api_client.get(URL, {"listing_id": listing.id})

    assert response.status_code == http.HTTP_200_OK
    assert [item["id"] for item in response.data["results"]] == [second.id, first.id]


def test_reviews_of_hidden_listing_are_hidden(api_client, listing_factory, make_review):
    listing = listing_factory()
    make_review(listing, 5)
    listing.is_active = False
    listing.save()

    response = api_client.get(URL, {"listing_id": listing.id})

    assert response.status_code == http.HTTP_404_NOT_FOUND


@pytest.mark.parametrize("query", [{}, {"listing_id": "abc"}])
def test_list_requires_listing_id(api_client, query):
    response = api_client.get(URL, query)

    assert response.status_code == http.HTTP_400_BAD_REQUEST
    assert "listing_id" in response.data["detail"]


def test_list_query_count(api_client, listing_factory, make_review, django_assert_num_queries):
    listing = listing_factory()
    for rating in (5, 4, 3):
        make_review(listing, rating)

    with django_assert_num_queries(3):  # listing visibility + COUNT + SELECT with authors
        api_client.get(URL, {"listing_id": listing.id})


# ---------- rating on listings ----------


def test_listing_shows_average_rating_and_count(api_client, listing_factory, make_review):
    listing = listing_factory()
    for rating in (5, 4, 4):
        make_review(listing, rating)

    detail = api_client.get(reverse("listings:detail", args=[listing.id])).data

    assert detail["avg_rating"] == 4.3
    assert detail["reviews_count"] == 3


def test_listing_without_reviews(api_client, listing_factory):
    listing = listing_factory()

    item = api_client.get(reverse("listings:list")).data["results"][0]

    assert item["id"] == listing.id
    assert item["avg_rating"] is None
    assert item["reviews_count"] == 0


def test_ratings_in_list_are_per_listing(api_client, listing_factory, make_review):
    good, bad = listing_factory(), listing_factory()
    make_review(good, 5)
    make_review(good, 5)
    make_review(bad, 1)

    results = api_client.get(reverse("listings:list")).data["results"]
    by_id = {item["id"]: item for item in results}

    assert (by_id[good.id]["avg_rating"], by_id[good.id]["reviews_count"]) == (5.0, 2)
    assert (by_id[bad.id]["avg_rating"], by_id[bad.id]["reviews_count"]) == (1.0, 1)


def test_listing_list_query_count_with_reviews(
    api_client, listing_factory, make_review, django_assert_num_queries
):
    for _ in range(3):
        listing = listing_factory()
        make_review(listing, 4)

    with django_assert_num_queries(2):  # ratings come from subqueries in the same SELECT
        api_client.get(reverse("listings:list"))


def test_created_listing_has_empty_rating(lessor, auth_client_factory):
    payload = {
        "title": "New",
        "description": "d",
        "price": "50.00",
        "rooms": 1,
        "property_type": "ROOM",
        "address": {
            "federal_state": "BE",
            "city": "Berlin",
            "street": "S 1",
            "postal_code": "10115",
        },
    }

    response = auth_client_factory(lessor).post(reverse("listings:list"), payload)

    assert response.data["avg_rating"] is None
    assert response.data["reviews_count"] == 0


def test_renter_group_can_add_reviews():
    codenames = Group.objects.get(name="Renter").permissions.values_list("codename", flat=True)

    assert "add_review" in codenames
