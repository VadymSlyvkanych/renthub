from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.common.constants import error_codes
from apps.users.choices import RoleChoices


class _HasRole(BasePermission):
    """Allows access if the user is in the role's auth group."""

    role: str

    def has_permission(self, request: Request, view: Any) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.has_role(self.role))


class IsLessor(_HasRole):
    role = RoleChoices.LESSOR
    message = "Only lessors can perform this action."
    code = error_codes.NOT_LESSOR


class IsRenter(_HasRole):
    role = RoleChoices.RENTER
    message = "Only renters can perform this action."
    code = error_codes.NOT_RENTER
