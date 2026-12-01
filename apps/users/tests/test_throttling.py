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


def _exhaust_limit(api_client, forwarded_for):
    payload = {"email": "nobody@example.com", "password": "wrong-password"}
    for _ in range(LIMIT):
        api_client.post(reverse("users:login"), payload, HTTP_X_FORWARDED_FOR=forwarded_for)


def test_behind_proxy_each_client_has_its_own_limit(api_client, settings):
    # Production: Caddy in front, every request comes from the proxy's address.
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}
    _exhaust_limit(api_client, "203.0.113.10")

    other_client = api_client.post(
        reverse("users:login"),
        {"email": "nobody@example.com", "password": "x"},
        HTTP_X_FORWARDED_FOR="198.51.100.20",
    )

    assert other_client.status_code == status.HTTP_401_UNAUTHORIZED  # not 429


def test_without_proxy_forged_header_does_not_bypass_limit(api_client, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 0}
    _exhaust_limit(api_client, "203.0.113.10")

    forged = api_client.post(
        reverse("users:login"),
        {"email": "nobody@example.com", "password": "x"},
        HTTP_X_FORWARDED_FOR="198.51.100.20",
    )

    assert forged.status_code == status.HTTP_429_TOO_MANY_REQUESTS
