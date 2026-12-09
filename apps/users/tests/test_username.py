import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status

from apps.users.models import User

pytestmark = pytest.mark.django_db

REGISTER_URL = reverse("users:register")
STRONG_PASSWORD = "Very-Str0ng-Pass"


def _register(client, **fields):
    payload = {"email": "anna@example.com", "password": STRONG_PASSWORD}
    payload.update(fields)
    return client.post(REGISTER_URL, payload, format="json")


# ---------- registration ----------


def test_register_with_username(api_client):
    response = _register(api_client, username="anna_s")

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["username"] == "anna_s"


def test_username_is_stored_as_typed(api_client):
    response = _register(api_client, username="  Anna.Schmidt ")

    assert response.data["username"] == "Anna.Schmidt"


@pytest.mark.parametrize("extra", [{}, {"username": ""}, {"username": "   "}])
def test_username_is_generated_from_email(api_client, extra):
    response = _register(api_client, email="Anna.Schmidt@mail.de", **extra)

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["username"] == "anna.schmidt"


def test_generated_username_gets_a_number_if_taken(api_client, user_factory):
    user_factory(email="anna@other.com")  # username "anna"

    response = _register(api_client, email="anna@example.com")

    assert response.data["username"] == "anna2"


@pytest.mark.parametrize("taken", ["anna_s", "ANNA_S"])
def test_taken_username_is_rejected_ignoring_case(api_client, user_factory, taken):
    user_factory(username="Anna_S")

    response = _register(api_client, username=taken)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "USERNAME_ALREADY_EXISTS"
    assert not User.objects.filter(email="anna@example.com").exists()


@pytest.mark.parametrize(
    "username",
    [
        "anna@home",  # "@" would make it look like an email
        "anna schmidt",  # Django's rules: no spaces
        "anna!",  # ... and only letters, digits, . + - _
        "a" * 151,  # at most 150 characters
    ],
)
def test_invalid_username_is_rejected(api_client, username):
    response = _register(api_client, username=username)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "username" in response.data["detail"]


def test_non_latin_letters_are_allowed(api_client):
    response = _register(api_client, username="Jürgen")

    assert response.status_code == status.HTTP_201_CREATED, response.data


# ---------- generation ----------


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("anna@example.com", "anna"),
        ("Anna.Schmidt+rent@example.com", "anna.schmidt+rent"),
        ("jürgen@example.com", "jürgen"),
        ("o'neil@example.com", "oneil"),  # characters Django doesn't allow are dropped
        ("'@example.com", "user"),  # nothing usable left
        (f"{'x' * 160}@example.com", "x" * 150),  # cut to the field's length
    ],
)
def test_generated_username(email, expected):
    assert User.objects.generate_username(email) == expected


def test_generated_username_checks_case_insensitively(user_factory):
    user_factory(username="Anna")

    assert User.objects.generate_username("anna@example.com") == "anna2"


def test_generated_long_username_keeps_its_number_within_the_limit(user_factory):
    user_factory(email=f"{'x' * 160}@one.com")

    generated = User.objects.generate_username(f"{'x' * 160}@two.com")

    assert generated == "x" * 149 + "2"


def test_create_superuser_without_username(db):
    admin = User.objects.create_superuser(email="root@example.com", password=STRONG_PASSWORD)

    assert admin.username == "root"


def test_full_clean_generates_missing_username(db):
    """Admin "add user" form: username can be left empty."""
    user = User(email="new@example.com")
    user.set_password(STRONG_PASSWORD)

    user.full_clean()

    assert user.username == "new"


# ---------- database ----------


def test_db_rejects_same_username_in_other_case(user_factory):
    user_factory(username="anna_s")
    other = user_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=other.pk).update(username="ANNA_S")


def test_model_validation_uses_djangos_username_rules(user_factory):
    user = user_factory()
    user.username = "anna schmidt"

    with pytest.raises(ValidationError) as exc_info:
        user.full_clean()

    assert "username" in exc_info.value.message_dict
