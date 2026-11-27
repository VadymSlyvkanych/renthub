from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.common.constants import error_codes

DEFAULT_OWNER_FIELD = "owner"


class IsOwner(BasePermission):
    """Object-level check: the object belongs to the current user.

    The owner FK name is taken from `view.owner_field` (default: "owner").
    """

    message = "You are not the owner of this object."
    code = error_codes.NOT_OWNER

    def has_object_permission(self, request: Request, view: Any, obj: Any) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        owner_field = getattr(view, "owner_field", DEFAULT_OWNER_FIELD)
        return getattr(obj, f"{owner_field}_id", None) == user.id
