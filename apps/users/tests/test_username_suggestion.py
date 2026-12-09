import pytest
from django.urls import reverse
from rest_framework import status

from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = reverse("users:username-suggestion")
LIMIT = 30  # USERNAME_SUGGESTION_THROTTLE_RATE default: 30/minute


def _suggest(client, email):
    return client.get(URL, {"email": email})


def test_suggests_first_part_of_email(api_client):
    response = _suggest(api_client, "Anna.Schmidt@mail.de")

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"username": "anna.schmidt"}


def test_adds_a_number_if_taken(api_client, user_factory):
    user_factory(username="anna")
    user_factory(username="Anna2")  # taken ignoring case

    response = _suggest(api_client, "anna@mail.de")

    assert response.data == {"username": "anna3"}


def test_nothing_is_created_or_reserved(api_client):
    _suggest(api_client, "anna@mail.de")

    assert not User.objects.exists()
    assert _suggest(api_client, "anna@other.de").data == {"username": "anna"}


def test_suggestion_can_be_used_to_register(api_client):
    suggested = _suggest(api_client, "anna@mail.de").data["username"]

    response = api_client.post(
        reverse("users:register"),
        {"email": "anna@mail.de", "username": suggested, "password": "Very-Str0ng-Pass"},
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["username"] == suggested


@pytest.mark.parametrize("query", [{}, {"email": ""}, {"email": "not-an-email"}])
def test_email_is_required_and_valid(api_client, query):
    response = api_client.get(URL, query)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.data["detail"]


def test_works_without_login_and_ignores_stale_token(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer broken-token")

    assert _suggest(api_client, "anna@mail.de").status_code == status.HTTP_200_OK


def test_is_rate_limited_separately_from_login(api_client):
    for _ in range(LIMIT):
        assert _suggest(api_client, "anna@mail.de").status_code == status.HTTP_200_OK

    response = _suggest(api_client, "anna@mail.de")

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert response.data["error"] == "THROTTLED"
    # The login/register limit is untouched.
    login = api_client.post(
        reverse("users:login"), {"login": "nobody", "password": "x"}, format="json"
    )
    assert login.status_code == status.HTTP_401_UNAUTHORIZED
