"""Shared pytest fixtures for all apps."""

from collections.abc import Callable, Iterable
from datetime import date, timedelta
from decimal import Decimal
from itertools import count

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.listings.choices import FederalState, PropertyType
from apps.listings.models import Address, Listing
from apps.reservations.choices import ReservationStatus
from apps.reservations.models import Reservation
from apps.users.choices import RoleChoices
from apps.users.models import User
from apps.users.repositories import UserRepository

DEFAULT_PASSWORD = "Sup3r-Secret-Pass"
_user_numbers = count(1)


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings) -> None:
    """PBKDF2 is slow on purpose; tests create many users, so use a fast hasher.

    Only affects tests; production keeps Django's default secure hashers.
    """
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def _clear_cache(settings) -> None:
    """Rate-limit counters are stored in the cache; start every test from zero.

    Always an in-memory cache in tests: in Docker CACHE_BACKEND=db would need
    database access even in tests that don't use the database.
    """
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    cache.clear()


@pytest.fixture(autouse=True)
def _media_root(settings, tmp_path) -> None:
    """Uploaded files go to a temporary folder, not to the project's media/."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user_factory(db) -> Callable[..., User]:
    def create(*, roles: Iterable[str] = (), **fields) -> User:
        number = next(_user_numbers)
        # Only what registration requires; the username is made from the email.
        fields.setdefault("email", f"user{number}@example.com")
        fields.setdefault("password", DEFAULT_PASSWORD)
        repository = UserRepository()
        user = repository.create(**fields)
        for role in roles:
            repository.add_role(user, role)
        return user

    return create


@pytest.fixture
def renter(user_factory) -> User:
    return user_factory(roles=[RoleChoices.RENTER])


@pytest.fixture
def lessor(user_factory) -> User:
    return user_factory(roles=[RoleChoices.LESSOR])


@pytest.fixture
def auth_client_factory() -> Callable[[User], APIClient]:
    """APIClient authenticated with a fresh JWT access token for the given user."""

    def create(user: User) -> APIClient:
        client = APIClient()
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    return create


@pytest.fixture
def listing_factory(user_factory) -> Callable[..., Listing]:
    """Create a listing with an address. Owner defaults to a new lessor.

    Address fields can be overridden with the `address` dict.
    """

    def create(*, owner: User | None = None, address: dict | None = None, **fields) -> Listing:
        owner = owner or user_factory(roles=[RoleChoices.LESSOR])
        fields.setdefault("title", "Bright apartment near the park")
        fields.setdefault("description", "Quiet area, close to public transport.")
        fields.setdefault("price", Decimal("80.00"))
        fields.setdefault("rooms", 2)
        fields.setdefault("property_type", PropertyType.APARTMENT)
        listing = Listing.objects.create(owner=owner, **fields)

        address_fields = {
            "federal_state": FederalState.BERLIN,
            "city": "Berlin",
            "district": "Mitte",
            "street": "Invalidenstraße 10",
            "postal_code": "10115",
            **(address or {}),
        }
        Address.objects.create(listing=listing, **address_fields)
        return listing

    return create


def days_from_today(days: int) -> date:
    """Date relative to today in the project time zone."""
    return timezone.localdate() + timedelta(days=days)


@pytest.fixture
def reservation_factory(user_factory, listing_factory) -> Callable[..., Reservation]:
    """Insert a reservation directly, bypassing business rules (past dates allowed).

    Defaults: new renter, new listing, check-in in 10 days, 3 nights, PENDING.
    """

    def create(
        *,
        listing: Listing | None = None,
        user: User | None = None,
        start: int = 10,
        nights: int = 3,
        status: str = ReservationStatus.PENDING,
    ) -> Reservation:
        listing = listing or listing_factory()
        user = user or user_factory(roles=[RoleChoices.RENTER])
        return Reservation.objects.create(
            listing=listing,
            user=user,
            start_date=days_from_today(start),
            end_date=days_from_today(start + nights),
            status=status,
            canceled_by=RoleChoices.RENTER if status == ReservationStatus.CANCELED else "",
            price_per_night=listing.price,
            total_price=listing.price * nights,
        )

    return create
