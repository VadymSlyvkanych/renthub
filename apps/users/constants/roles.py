"""Roles are stored as Django auth groups. This is the single mapping between
the role value used in the API (RENTER/LESSOR) and the group name in the DB."""

from apps.users.choices import RoleChoices

RENTER_GROUP = "Renter"
LESSOR_GROUP = "Lessor"

ROLE_TO_GROUP: dict[str, str] = {
    RoleChoices.RENTER: RENTER_GROUP,
    RoleChoices.LESSOR: LESSOR_GROUP,
}
GROUP_TO_ROLE: dict[str, str] = {group: role for role, group in ROLE_TO_GROUP.items()}

# Roles every new user gets at registration: anyone can both rent and let out.
# An administrator removes a role in the admin (Users -> Groups) if needed.
DEFAULT_ROLES: tuple[str, ...] = (RoleChoices.RENTER, RoleChoices.LESSOR)
