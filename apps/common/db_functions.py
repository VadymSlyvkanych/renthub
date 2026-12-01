from django.db.models import CharField, Func


class Hex(Func):
    """HEX(value): native in SQLite and MySQL.

    Comparing HEX() of two strings compares their bytes, so the result does not
    depend on the database collation (MySQL's default one ignores case).
    """

    function = "HEX"
    output_field = CharField()
