import re

import django.contrib.auth.validators
import django.db.models.functions.text
from django.db import migrations, models


def fill_usernames(apps, schema_editor):
    """Existing users get a username from their email's local part.

    A frozen copy of UserManager.generate_username (migrations must not
    depend on code that may change later).
    """
    User = apps.get_model("users", "User")
    taken = set()
    for user in User.objects.order_by("id"):
        base = re.sub(r"[^\w.+-]", "", user.email.lower().split("@")[0]) or "user"
        number = 1
        while True:
            suffix = "" if number == 1 else str(number)
            candidate = base[: 150 - len(suffix)] + suffix
            if candidate.lower() not in taken:
                break
            number += 1
        taken.add(candidate.lower())
        user.username = candidate
        user.save(update_fields=["username"])


class Migration(migrations.Migration):
    """Bring back Django's own username field (removed in 0001) as a second
    login, unique ignoring case."""

    dependencies = [
        ("users", "0004_email_lowercase_check_hex"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="username",
            field=models.CharField(max_length=150, null=True),
        ),
        migrations.RunPython(fill_usernames, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="username",
            field=models.CharField(
                error_messages={"unique": "A user with that username already exists."},
                help_text="Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.",
                max_length=150,
                unique=True,
                validators=[django.contrib.auth.validators.UnicodeUsernameValidator()],
                verbose_name="username",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("username"),
                name="user_username_unique_ci",
            ),
        ),
    ]
