import pytest
from django.urls import reverse
from rest_framework import status

from apps.common.constants import error_codes
from apps.conftest import DEFAULT_PASSWORD

pytestmark = pytest.mark.django_db

LOGIN_URL = reverse("users:login")
REFRESH_URL = reverse("users:refresh")
LOGOUT_URL = reverse("users:logout")
ME_URL = reverse("users:me")


def _login(client, login, password=DEFAULT_PASSWORD):
    return client.post(LOGIN_URL, {"login": login, "password": password}, format="json")


def _bearer(client, token):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


# ---------- login ----------


def test_login_returns_tokens_and_user(api_client, renter):
    response = _login(api_client, renter.email)

    assert response.status_code == status.HTTP_200_OK
    assert set(response.data) == {"access", "refresh", "user"}
    assert response.data["user"]["email"] == renter.email
    assert response.data["user"]["roles"] == ["RENTER"]


def test_login_updates_last_login(api_client, renter):
    assert renter.last_login is None

    _login(api_client, renter.email)

    renter.refresh_from_db()
    assert renter.last_login is not None


def test_login_email_is_case_insensitive(api_client, user_factory):
    user_factory(email="anna@example.com")

    response = _login(api_client, "  ANNA@Example.com ")

    assert response.status_code == status.HTTP_200_OK


INVALID_CREDENTIALS_RESPONSE = {
    "error": "INVALID_CREDENTIALS",
    "detail": "Invalid login or password.",
}


def test_login_with_unknown_email(api_client):
    response = _login(api_client, "nobody@example.com")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data == INVALID_CREDENTIALS_RESPONSE


def test_login_with_wrong_password(api_client, renter):
    response = _login(api_client, renter.email, "wrong-password")

    # Same response as for an unknown email: no hint which emails exist.
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data == INVALID_CREDENTIALS_RESPONSE


def test_inactive_user_cannot_login(api_client, user_factory):
    user = user_factory(is_active=False)

    response = _login(api_client, user.email)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == "INVALID_CREDENTIALS"


def test_login_requires_password(api_client):
    response = api_client.post(LOGIN_URL, {"login": "anna"}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.data["detail"]


@pytest.mark.parametrize("login", [None, "", "   "])
def test_login_requires_login(api_client, login):
    payload = {"password": "x"} if login is None else {"login": login, "password": "x"}

    response = api_client.post(LOGIN_URL, payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "login" in response.data["detail"]


# ---------- login by username ----------


def test_login_with_username(api_client, user_factory):
    user = user_factory(email="anna@example.com", username="anna_s")

    response = _login(api_client, "anna_s")

    assert response.status_code == status.HTTP_200_OK, response.data
    assert response.data["user"]["id"] == user.id
    assert response.data["user"]["username"] == "anna_s"


def test_login_username_is_case_insensitive(api_client, user_factory):
    user_factory(username="anna_s")

    assert _login(api_client, " Anna_S ").status_code == status.HTTP_200_OK


def test_wrong_password_with_username_gives_the_same_error(api_client, user_factory):
    user_factory(username="anna_s")

    response = _login(api_client, "anna_s", password="Wrong-Pass-123")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data == INVALID_CREDENTIALS_RESPONSE


def test_unknown_username_gives_the_same_error(api_client):
    response = _login(api_client, "nobody_here")

    assert response.data == INVALID_CREDENTIALS_RESPONSE


def test_inactive_user_cannot_log_in_with_username(api_client, user_factory):
    user_factory(username="anna_s", is_active=False)

    assert _login(api_client, "anna_s").status_code == status.HTTP_401_UNAUTHORIZED


def test_old_email_field_still_works(api_client, renter):
    """Clients written before login-by-username send {"email": ...}."""
    response = api_client.post(
        LOGIN_URL, {"email": renter.email, "password": DEFAULT_PASSWORD}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK


def test_admin_login_accepts_username(client, user_factory):
    user_factory(username="boss", is_staff=True, is_superuser=True)

    assert client.login(username="boss", password=DEFAULT_PASSWORD)


def test_login_ignores_stale_auth_header(api_client, renter):
    _bearer(api_client, "broken-token")

    response = _login(api_client, renter.email)

    assert response.status_code == status.HTTP_200_OK


# ---------- me ----------


def test_me_returns_current_user(api_client, renter):
    access = _login(api_client, renter.email).data["access"]

    response = _bearer(api_client, access).get(ME_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["id"] == renter.id
    assert response.data["email"] == renter.email


def test_me_requires_token(api_client):
    response = api_client.get(ME_URL)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == error_codes.NOT_AUTHENTICATED


def test_me_rejects_refresh_token_used_as_access(api_client, renter):
    refresh = _login(api_client, renter.email).data["refresh"]

    response = _bearer(api_client, refresh).get(ME_URL)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_me_rejects_deactivated_user(api_client, renter):
    access = _login(api_client, renter.email).data["access"]
    renter.is_active = False
    renter.save()

    response = _bearer(api_client, access).get(ME_URL)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# ---------- refresh ----------


def test_refresh_returns_new_tokens(api_client, renter):
    refresh = _login(api_client, renter.email).data["refresh"]

    response = api_client.post(REFRESH_URL, {"refresh": refresh}, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert set(response.data) == {"access", "refresh"}
    assert response.data["refresh"] != refresh


def test_old_refresh_token_is_revoked_after_rotation(api_client, renter):
    refresh = _login(api_client, renter.email).data["refresh"]
    api_client.post(REFRESH_URL, {"refresh": refresh}, format="json")

    response = api_client.post(REFRESH_URL, {"refresh": refresh}, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == "TOKEN_NOT_VALID"


def test_refresh_token_of_deleted_user_is_invalid_not_a_server_error(api_client, user_factory):
    """After `seed --reset` a browser may still hold a token of a deleted user."""
    user = user_factory()
    refresh = _login(api_client, user.email).data["refresh"]
    user.delete()

    response = api_client.post(REFRESH_URL, {"refresh": refresh}, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == "TOKEN_NOT_VALID"


def test_refresh_with_invalid_token(api_client):
    response = api_client.post(REFRESH_URL, {"refresh": "garbage"}, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["error"] == "TOKEN_NOT_VALID"


# ---------- logout ----------


def test_logout_revokes_refresh_token(api_client, renter):
    tokens = _login(api_client, renter.email).data
    _bearer(api_client, tokens["access"])

    response = api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    refresh_response = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]}, format="json")
    assert refresh_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_logout_twice_fails(api_client, renter):
    tokens = _login(api_client, renter.email).data
    _bearer(api_client, tokens["access"])
    api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json")

    response = api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "INVALID_REFRESH_TOKEN"


def test_logout_requires_authentication(api_client, renter):
    refresh = _login(api_client, renter.email).data["refresh"]

    response = api_client.post(LOGOUT_URL, {"refresh": refresh}, format="json")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_logout_cannot_revoke_someone_elses_token(api_client, renter, lessor):
    victim_refresh = _login(api_client, lessor.email).data["refresh"]
    attacker_access = _login(api_client, renter.email).data["access"]
    _bearer(api_client, attacker_access)

    response = api_client.post(LOGOUT_URL, {"refresh": victim_refresh}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    api_client.credentials()
    still_valid = api_client.post(REFRESH_URL, {"refresh": victim_refresh}, format="json")
    assert still_valid.status_code == status.HTTP_200_OK


@pytest.mark.parametrize("payload", [{}, {"refresh": "garbage"}])
def test_logout_with_missing_or_invalid_token(api_client, renter, payload):
    access = _login(api_client, renter.email).data["access"]
    _bearer(api_client, access)

    response = api_client.post(LOGOUT_URL, payload, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
