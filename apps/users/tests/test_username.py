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
    payload = {"first_name": "Anna", "email": "anna@example.com", "password": STRONG_PASSWORD}
    payload.update(fields)
    return client.post(REGISTER_URL, payload, format="json")


# ---------- registration ----------


def test_register_with_username(api_client):
    response = _register(api_client, username="anna_s")

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["username"] == "anna_s"


def test_username_is_stored_lowercase(api_client):
    response = _register(api_client, username="  Anna.Schmidt ")

    assert response.data["username"] == "anna.schmidt"


@pytest.mark.parametrize("extra", [{}, {"username": ""}, {"username": "   "}])
def test_username_is_generated_from_email(api_client, extra):
    response = _register(api_client, email="Anna.Schmidt+rent@mail.de", **extra)

    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert response.data["username"] == "anna.schmidtrent"


def test_taken_username_is_rejected(api_client, user_factory):
    user_factory(username="anna_s")

    response = _register(api_client, username="ANNA_S")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "USERNAME_ALREADY_EXISTS"
    assert not User.objects.filter(email="anna@example.com").exists()


@pytest.mark.parametrize(
    "username",
    [
        "an",  # too short
        "a" * 31,  # too long
        "anna@home",  # "@" would make it look like an email
        "anna schmidt",  # space
        "1anna",  # must start with a letter
        "änna",  # latin letters only
    ],
)
def test_invalid_username_is_rejected(api_client, username):
    response = _register(api_client, username=username)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "username" in response.data["detail"]


# ---------- generation ----------


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("anna@example.com", "anna"),
        ("Anna.Schmidt@example.com", "anna.schmidt"),
        ("jürgen@example.com", "jrgen"),  # non-latin letters dropped
        ("42@example.com", "user42"),  # must start with a letter
        ("a@example.com", "a00"),  # padded to the minimum length
        (f"{'x' * 40}@example.com", "x" * 30),  # cut to the maximum length
    ],
)
def test_generated_username(email, expected):
    assert User.objects.generate_username(email) == expected


def test_generated_username_gets_a_number_if_taken(user_factory):
    user_factory(email="anna@one.com")  # -> anna
    user_factory(email="anna@two.com")  # -> anna2

    assert User.objects.generate_username("anna@three.com") == "anna3"


def test_generated_long_username_keeps_its_number_within_the_limit(user_factory):
    user_factory(email=f"{'x' * 40}@one.com")

    generated = User.objects.generate_username(f"{'x' * 40}@two.com")

    assert generated == "x" * 29 + "2"


def test_createsuperuser_path_without_username(db):
    admin = User.objects.create_superuser(email="root@example.com", password=STRONG_PASSWORD)

    assert admin.username == "root"


def test_full_clean_generates_missing_username(db):
    """Admin "add user" form: username can be left empty."""
    user = User(email="new@example.com", first_name="New")
    user.set_password(STRONG_PASSWORD)

    user.full_clean()

    assert user.username == "new"


# ---------- database ----------


def test_db_rejects_uppercase_username(user_factory):
    user = user_factory(username="anna_s")

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(username="Anna_S")


def test_db_rejects_duplicate_username(user_factory):
    user_factory(username="anna_s")
    other = user_factory()

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=other.pk).update(username="anna_s")


def test_model_validation_rejects_bad_username(user_factory):
    user = user_factory()
    user.username = "anna@home"

    with pytest.raises(ValidationError) as exc_info:
        user.full_clean()

    assert "username" in exc_info.value.message_dict
