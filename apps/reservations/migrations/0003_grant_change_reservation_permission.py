from django.db import migrations

# Frozen values: migrations must not import app code that may change later.
GROUPS = ("Renter", "Lessor")  # renter cancels, lessor confirms/rejects/checks in
APP_LABEL = "reservations"
MODEL = "reservation"
CODENAME = "change_reservation"


def _permission(apps):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(app_label=APP_LABEL, model=MODEL)
    permission, _ = Permission.objects.get_or_create(
        content_type=content_type,
        codename=CODENAME,
        defaults={"name": f"Can change {MODEL}"},
    )
    return permission


def grant(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    permission = _permission(apps)
    for name in GROUPS:
        group, _ = Group.objects.get_or_create(name=name)
        group.permissions.add(permission)


def revoke(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    permission = _permission(apps)
    for group in Group.objects.filter(name__in=GROUPS):
        group.permissions.remove(permission)


class Migration(migrations.Migration):
    dependencies = [("reservations", "0002_grant_renter_reservation_permissions")]

    operations = [migrations.RunPython(grant, revoke)]
