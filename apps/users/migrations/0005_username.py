import re

import django.core.validators
import django.db.models.functions.text
import django.db.models.lookups
from django.db import migrations, models

import apps.common.db_functions

USERNAME_REGEX = "^[a-z][a-z0-9_.-]{2,29}$"
USERNAME_HELP = (
    '3-30 characters: latin letters, digits, "_", "." or "-", starting with a letter.'
)


def fill_usernames(apps, schema_editor):
    """Existing users get a username from their email's local part.

    A frozen copy of UserManager.generate_username (migrations must not
    depend on code that may change later).
    """
    User = apps.get_model("users", "User")
    taken = set()
    for user in User.objects.order_by("id"):
        base = re.sub(r"[^a-z0-9_.-]", "", user.email.lower().split("@")[0])
        if not base[:1].isalpha():
            base = "user" + base
        base = base.ljust(3, "0")
        number = 1
        while True:
            suffix = "" if number == 1 else str(number)
            candidate = base[: 30 - len(suffix)] + suffix
            if candidate not in taken:
                break
            number += 1
        taken.add(candidate)
        user.username = candidate
        user.save(update_fields=["username"])


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0004_email_lowercase_check_hex"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="username",
            field=models.CharField(max_length=30, null=True),
        ),
        migrations.RunPython(fill_usernames, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="username",
            field=models.CharField(
                help_text=USERNAME_HELP,
                max_length=30,
                unique=True,
                validators=[
                    django.core.validators.MinLengthValidator(3),
                    django.core.validators.RegexValidator(
                        USERNAME_REGEX, USERNAME_HELP, flags=re.RegexFlag["IGNORECASE"]
                    ),
                ],
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=django.db.models.lookups.Exact(
                    apps.common.db_functions.Hex("username"),
                    apps.common.db_functions.Hex(
                        django.db.models.functions.text.Lower("username")
                    ),
                ),
                name="user_username_lowercase",
            ),
        ),
    ]
