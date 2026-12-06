"""Database-level CHECK constraints shared by the apps.

`choices=` and `max_length` on a TextField are checked by Django forms and
serializers only; these constraints make the database reject bad values too
(update(), bulk_create(), raw SQL, other clients). Supported by SQLite and MySQL 8.
"""

from django.db.models import CheckConstraint, TextChoices
from django.db.models.functions import Length
from django.db.models.lookups import In, LessThanOrEqual

from apps.common.db_functions import Hex


def is_choice(field: str, choices: type[TextChoices]) -> In:
    """Condition: the field holds exactly one of the choice values.

    Compared byte by byte via HEX(): a plain `field IN ('PENDING', ...)` would
    also accept 'pending' or 'PÉNDING' in MySQL, whose default collation ignores
    case and accents. The constraint in the migration lists the values in hex.
    """
    hex_values = sorted(value.encode().hex().upper() for value in choices.values)
    return In(Hex(field), hex_values)


def choices_check(field: str, choices: type[TextChoices], name: str) -> CheckConstraint:
    return CheckConstraint(condition=is_choice(field, choices), name=name)


def max_length_check(field: str, max_length: int, name: str) -> CheckConstraint:
    """Text length (in characters) is at most max_length.

    A TextField's max_length is not stored in the database (TEXT has no length
    limit to set), so without this the limit holds only for forms and the API.
    """
    return CheckConstraint(condition=LessThanOrEqual(Length(field), max_length), name=name)
