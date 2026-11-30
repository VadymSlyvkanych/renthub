from decimal import Decimal

import django.core.validators
from django.db import migrations, models

CENT = Decimal("0.01")


def fill_price_per_night(apps, schema_editor):
    """Existing bookings: price per night = total / nights (exact for our data)."""
    Reservation = apps.get_model("reservations", "Reservation")
    for reservation in Reservation.objects.all():
        nights = (reservation.end_date - reservation.start_date).days
        price = (reservation.total_price / nights).quantize(CENT)
        Reservation.objects.filter(pk=reservation.pk).update(price_per_night=price)


class Migration(migrations.Migration):
    dependencies = [("reservations", "0003_grant_change_reservation_permission")]

    operations = [
        # 1. add as nullable, 2. fill from existing totals, 3. make it required
        migrations.AddField(
            model_name="reservation",
            name="price_per_night",
            field=models.DecimalField(decimal_places=2, max_digits=10, null=True),
        ),
        migrations.RunPython(fill_price_per_night, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="reservation",
            name="price_per_night",
            field=models.DecimalField(
                decimal_places=2,
                max_digits=10,
                validators=[django.core.validators.MinValueValidator(Decimal("0.01"))],
            ),
        ),
        migrations.AlterField(
            model_name="reservation",
            name="total_price",
            field=models.DecimalField(
                decimal_places=2,
                max_digits=12,
                validators=[django.core.validators.MinValueValidator(Decimal("0.01"))],
            ),
        ),
        migrations.AddConstraint(
            model_name="reservation",
            constraint=models.CheckConstraint(
                condition=models.Q(price_per_night__gt=0),
                name="reservation_price_per_night_positive",
            ),
        ),
    ]
