import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.common.constants import error_codes
from apps.users.choices import RoleChoices
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = reverse("users:register")
STRONG_PASSWORD = "Sup3r-Secret-Pass"


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def _payload(**overrides):
    data = {
        "first_name": "Anna",
        "last_name": "Schmidt",
        "email": "anna@example.com",
        "password": STRONG_PASSWORD,
    }
    data.update(overrides)
    return data


def test_new_user_gets_both_roles(client):
    response = client.post(URL, _payload(), format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["email"] == "anna@example.com"
    assert response.data["roles"] == [RoleChoices.LESSOR, RoleChoices.RENTER]
    assert "password" not in response.data
    assert set(response.data) == {
        "id",
        "email",
        "username",
        "first_name",
        "last_name",
        "roles",
        "date_joined",
    }


def test_new_user_is_in_both_groups(client):
    client.post(URL, _payload(), format="json")

    user = User.objects.get(email="anna@example.com")
    assert sorted(user.groups.values_list("name", flat=True)) == ["Lessor", "Renter"]


def test_role_in_request_is_ignored(client):
    """The client can't choose or limit roles: that is the administrator's job."""
    response = client.post(URL, _payload(role="ADMIN"), format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["roles"] == [RoleChoices.LESSOR, RoleChoices.RENTER]


def test_new_user_can_both_book_and_create_listings(client, auth_client_factory):
    client.post(URL, _payload(), format="json")
    user = User.objects.get(email="anna@example.com")

    assert user.has_perm("listings.add_listing")
    assert user.has_perm("reservations.add_reservation")


def test_password_is_stored_hashed(client):
    client.post(URL, _payload(), format="json")

    user = User.objects.get(email="anna@example.com")
    assert user.password != STRONG_PASSWORD
    assert user.check_password(STRONG_PASSWORD)


def test_email_is_normalized_to_lowercase(client):
    response = client.post(URL, _payload(email="  Anna@Example.COM "), format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["email"] == "anna@example.com"


def test_last_name_is_optional(client):
    payload = _payload()
    del payload["last_name"]

    response = client.post(URL, payload, format="json")

    assert response.status_code == status.HTTP_201_CREATED


@pytest.mark.parametrize("email", ["anna@example.com", "ANNA@example.com"])
def test_duplicate_email_is_rejected(client, email):
    client.post(URL, _payload(), format="json")

    response = client.post(URL, _payload(email=email), format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "EMAIL_ALREADY_EXISTS"
    assert User.objects.count() == 1


@pytest.mark.parametrize(
    "password",
    [
        "short1",  # too short
        "12345678901",  # numeric only
        "password123",  # too common
        "anna@example.com",  # similar to email
    ],
)
def test_weak_password_is_rejected(client, password):
    response = client.post(URL, _payload(password=password), format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == error_codes.VALIDATION_ERROR
    assert "password" in response.data["detail"]
    assert not User.objects.exists()


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"email": "not-an-email"}, "email"),
    ],
)
def test_invalid_fields_are_rejected(client, overrides, field):
    response = client.post(URL, _payload(**overrides), format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.data["detail"]


def test_missing_required_fields(client):
    response = client.post(URL, {}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert set(response.data["detail"]) == {"email", "password"}


@pytest.mark.parametrize("first_name", [None, "", "   "])
def test_name_is_optional(client, first_name):
    payload = _payload()
    if first_name is None:
        del payload["first_name"]
    else:
        payload["first_name"] = first_name

    response = client.post(URL, payload, format="json")

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["first_name"] == ""
    assert response.data["username"] == "anna"  # the public name


def test_privileged_fields_are_ignored(client):
    response = client.post(
        URL, _payload(is_staff=True, is_superuser=True, is_active=False), format="json"
    )

    assert response.status_code == status.HTTP_201_CREATED
    user = User.objects.get(email="anna@example.com")
    assert not user.is_staff
    assert not user.is_superuser
    assert user.is_active


def test_register_ignores_stale_auth_header(client):
    client.credentials(HTTP_AUTHORIZATION="Bearer broken-token")

    response = client.post(URL, _payload(), format="json")

    assert response.status_code == status.HTTP_201_CREATED


def test_only_post_is_allowed(client):
    response = client.get(URL)

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    assert response.data["error"] == "METHOD_NOT_ALLOWED"
