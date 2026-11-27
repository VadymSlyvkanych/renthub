from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.common.constants import error_codes


def HasPermission(perm: str) -> type[BasePermission]:  # noqa: N802 (used like a class)
    """Permission class that checks a Django permission, e.g. "listings.add_listing".

    Usage: permission_classes = [IsAuthenticated, HasPermission("listings.add_listing")]

    Permissions come from the user's groups (Lessor/Renter), so what a role may do
    is configured in the admin, not hard-coded. Django caches the user's
    permissions for the request, so several checks cost one query.
    """

    class _HasPermission(BasePermission):
        message = "You do not have permission to perform this action."
        code = error_codes.PERMISSION_DENIED

        def has_permission(self, request: Request, view: Any) -> bool:
            user = request.user
            return bool(user and user.is_authenticated and user.has_perm(perm))

    _HasPermission.__name__ = f"HasPermission[{perm}]"
    return _HasPermission
