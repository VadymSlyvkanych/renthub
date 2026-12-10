"""Users in the admin: passwords are always stored hashed."""

import pytest
from django.contrib.auth import authenticate
from django.urls import reverse

from apps.users.models import User

pytestmark = pytest.mark.django_db

ADD_URL = reverse("admin:users_user_add")
PASSWORD = "Very-Str0ng-Pass"
PASSWORD_URL = "../password/"  # relative link on the change page (Django's UserChangeForm)


@pytest.fixture
def admin_client_(client, user_factory):
    client.force_login(user_factory(is_staff=True, is_superuser=True))
    return client


def _add(client, **fields):
    data = {
        "email": "new@example.com",
        "username": "",
        "usable_password": "true",
        "password1": PASSWORD,
        "password2": PASSWORD,
        **fields,
    }
    return client.post(ADD_URL, data)


def test_admin_creates_user_with_hashed_password(admin_client_):
    response = _add(admin_client_, username="newbie")

    assert response.status_code == 302, response.context["adminform"].form.errors
    user = User.objects.get(email="new@example.com")
    assert user.password != PASSWORD  # not stored as typed
    assert user.password.startswith(("md5$", "pbkdf2_"))
    assert authenticate(username="newbie", password=PASSWORD) == user


def test_username_is_optional_in_admin(admin_client_):
    _add(admin_client_, email="Anna.Schmidt@Example.com")

    user = User.objects.get(email="anna.schmidt@example.com")  # normalized as well
    assert user.username == "anna.schmidt"


def test_passwords_must_match(admin_client_):
    response = _add(admin_client_, password2="Other-Str0ng-Pass")

    assert response.status_code == 200
    assert not User.objects.filter(email="new@example.com").exists()


def test_duplicate_email_in_other_case_is_rejected(admin_client_, user_factory):
    user_factory(email="taken@example.com")

    response = _add(admin_client_, email="TAKEN@example.com")

    assert response.status_code == 200
    assert User.objects.filter(email="taken@example.com").count() == 1


def test_change_page_has_no_editable_password(admin_client_, user_factory):
    user = user_factory()

    response = admin_client_.get(reverse("admin:users_user_change", args=[user.pk]))

    form = response.context["adminform"].form
    assert response.status_code == 200
    assert not form.fields["password"].widget.is_hidden
    assert form.fields["password"].disabled  # shown as a summary, not a text input
    # a link to the separate change-password form instead
    assert PASSWORD_URL.format(pk=user.pk) in response.content.decode()


def test_admin_changes_password_through_the_password_form(admin_client_, user_factory):
    user = user_factory()
    url = reverse("admin:auth_user_password_change", args=[user.pk])

    response = admin_client_.post(
        url, {"password1": PASSWORD, "password2": PASSWORD, "usable_password": "true"}
    )

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_users_list_renders_with_roles(admin_client_, user_factory):
    user_factory(roles=["LESSOR"])

    response = admin_client_.get(reverse("admin:users_user_changelist"))

    assert response.status_code == 200
    assert b"LESSOR" in response.content
