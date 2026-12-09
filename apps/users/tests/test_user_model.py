import pytest
from django.contrib.auth import authenticate
from django.core.management import call_command

from apps.users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "Sup3r-Secret-Pass"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Anna@Example.COM", "anna@example.com"),
        ("  anna@example.com  ", "anna@example.com"),
        ("", ""),
        (None, ""),
    ],
)
def test_normalize_email(raw, expected):
    assert User.objects.normalize_email(raw) == expected


def test_create_user_lowercases_whole_email():
    user = User.objects.create_user(email="Anna.Schmidt@Example.COM", password=PASSWORD)

    assert user.email == "anna.schmidt@example.com"


def test_create_superuser_lowercases_email():
    user = User.objects.create_superuser(email="Admin@Example.com", password=PASSWORD)

    assert user.email == "admin@example.com"


def test_createsuperuser_command_lowercases_email(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", PASSWORD)

    call_command(
        "createsuperuser",
        interactive=False,
        email="Boss@Example.com",
        verbosity=0,
    )

    # Only the email and the password are asked; the username comes from the email.
    assert User.objects.filter(
        email="boss@example.com", username="boss", is_superuser=True
    ).exists()


def test_save_normalizes_email_on_update():
    user = User.objects.create_user(email="anna@example.com", password=PASSWORD)

    user.email = "NEW@Example.com"
    user.save()

    user.refresh_from_db()
    assert user.email == "new@example.com"


def test_create_user_without_email_fails():
    with pytest.raises(ValueError):
        User.objects.create_user(email="   ", password=PASSWORD)


@pytest.mark.parametrize("login", ["anna@example.com", "ANNA@Example.com", " Anna@example.com "])
def test_authenticate_is_case_insensitive(login):
    User.objects.create_user(email="anna@example.com", password=PASSWORD)

    user = authenticate(username=login, password=PASSWORD)

    assert user is not None
    assert user.email == "anna@example.com"
