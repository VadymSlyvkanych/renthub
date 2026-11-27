from django.db import migrations

# Frozen copy of the mapping: migrations must not import app code that may change.
ROLE_TO_GROUP = {"RENTER": "Renter", "LESSOR": "Lessor"}


def create_groups_and_move_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("users", "User")

    groups = {
        role: Group.objects.get_or_create(name=name)[0] for role, name in ROLE_TO_GROUP.items()
    }
    for user in User.objects.all():
        if user.role in groups:
            user.groups.add(groups[user.role])


def restore_role_field(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("users", "User")

    lessor_group = Group.objects.filter(name=ROLE_TO_GROUP["LESSOR"]).first()
    if lessor_group:
        User.objects.filter(groups=lessor_group).update(role="LESSOR")
    Group.objects.filter(name__in=ROLE_TO_GROUP.values()).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("users", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_groups_and_move_roles, restore_role_field),
        migrations.RemoveField(model_name="user", name="role"),
    ]
