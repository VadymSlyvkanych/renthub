from django.db import migrations

# Frozen values: migrations must not import app code that may change later.
RENTER_GROUP = "Renter"
APP_LABEL = "reservations"
MODEL = "reservation"
ACTIONS = ("add",)


def _reservation_permissions(apps):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")

    # On a fresh database Django creates permissions only after all migrations
    # (post_migrate), so make sure they exist here.
    content_type, _ = ContentType.objects.get_or_create(app_label=APP_LABEL, model=MODEL)
    return [
        Permission.objects.get_or_create(
            content_type=content_type,
            codename=f"{action}_{MODEL}",
            defaults={"name": f"Can {action} {MODEL}"},
        )[0]
        for action in ACTIONS
    ]


def grant(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    group, _ = Group.objects.get_or_create(name=RENTER_GROUP)
    group.permissions.add(*_reservation_permissions(apps))


def revoke(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    group = Group.objects.filter(name=RENTER_GROUP).first()
    if group:
        group.permissions.remove(*_reservation_permissions(apps))


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("users", "0002_roles_as_groups"),
        ("reservations", "0001_initial"),
    ]

    operations = [migrations.RunPython(grant, revoke)]
