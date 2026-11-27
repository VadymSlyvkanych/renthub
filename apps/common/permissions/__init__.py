from apps.common.permissions.model_permissions import HasPermission
from apps.common.permissions.ownership import IsOwner
from apps.common.permissions.roles import IsLessor, IsRenter

__all__ = ["HasPermission", "IsLessor", "IsOwner", "IsRenter"]
