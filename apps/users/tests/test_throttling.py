import pytest
from django.urls import reverse
from rest_framework import status

pytestmark = pytest.mark.django_db

LIMIT = 10  # AUTH_THROTTLE_RATE default: 10/minute


def test_login_is_rate_limited(api_client):
    payload = {"email": "nobody@example.com", "password": "wrong-password"}
    for _ in range(LIMIT):
        assert api_client.post(reverse("users:login"), payload).status_code == 401

    response = api_client.post(reverse("users:login"), payload)

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert response.data["error"] == "THROTTLED"
    assert response.has_header("Retry-After")


def test_registration_shares_the_auth_limit(api_client):
    for _ in range(LIMIT):
        api_client.post(reverse("users:login"), {"email": "a@example.com", "password": "x"})

    response = api_client.post(reverse("users:register"), {})

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS


def test_other_endpoints_are_not_limited(api_client):
    for _ in range(LIMIT + 5):
        assert api_client.get(reverse("listings:list")).status_code == status.HTTP_200_OK
