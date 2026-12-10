from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from apps.users.models import User


class UserCreateForm(AdminUserCreationForm):
    """Admin "add user": password twice and stored hashed (a plain ModelAdmin
    would save the typed password as is, and nobody could log in with it)."""

    class Meta:
        model = User
        fields = ("email", "username")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Optional, as at registration: made from the email (User.clean_fields).
        self.fields["username"].required = False


class UserEditForm(UserChangeForm):
    """Admin "change user": the password is shown as a hash summary with a link
    to Django's change-password form, never as an editable text field."""

    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    add_form = UserCreateForm
    form = UserEditForm

    list_display = (
        "id",
        "email",
        "username",
        "first_name",
        "last_name",
        "roles_display",
        "is_active",
    )
    list_filter = ("groups", "is_active", "is_staff")
    search_fields = ("email", "username", "first_name", "last_name")
    ordering = ("id",)
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "date_joined")

    fieldsets = (
        (None, {"fields": ("email", "username", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        # Roles are the groups (Renter, Lessor).
        (
            "Roles and permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username", "usable_password", "password1", "password2"),
            },
        ),
    )

    @admin.display(description="Roles")
    def roles_display(self, obj: User) -> str:
        return ", ".join(obj.roles)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups")
