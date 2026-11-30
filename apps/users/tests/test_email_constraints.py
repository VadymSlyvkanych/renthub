"""The database itself guarantees one account per email, whatever the case."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.conftest import DEFAULT_PASSWORD
from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_update_bypassing_save_cannot_store_uppercase(user_factory):
    user = user_factory(email="anna@example.com")

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(email="Anna@Example.com")


def test_bulk_create_cannot_store_uppercase():
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email="Max@Example.com", password="x")])


def test_same_email_in_other_case_cannot_be_stored_twice(user_factory):
    user_factory(email="anna@example.com")
    other = user_factory(email="other@example.com")

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=other.pk).update(email="anna@example.com")


def test_full_clean_normalizes_instead_of_rejecting():
    # e.g. an admin form: "Anna@Example.com" is accepted and stored lowercase
    user = User(email="  Anna@Example.COM ", first_name="Anna")
    user.set_password(DEFAULT_PASSWORD)

    user.full_clean()
    user.save()

    assert User.objects.get().email == "anna@example.com"


def test_full_clean_reports_duplicate_in_other_case(user_factory):
    user_factory(email="anna@example.com")
    duplicate = User(email="ANNA@example.com", first_name="Anna", password="x")

    with pytest.raises(ValidationError):
        duplicate.full_clean()


def test_constraints_are_declared():
    names = {constraint.name for constraint in User._meta.constraints}

    assert {"user_email_lowercase", "user_email_unique_ci"} <= names
