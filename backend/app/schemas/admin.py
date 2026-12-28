from pydantic import BaseModel, ConfigDict, Field

from app.core.roles import UserRole
from app.core.moderator_permissions import ModeratorPermission
from app.schemas.user import UserRead

class UserRoleUpdate(BaseModel):
    role: UserRole
    
class ModeratorPermissionsUpdate(BaseModel):
    permissions: list[ModeratorPermission] = Field(max_length=4)
    
class AdminUserRead(UserRead):
    moderator_permission: list[ModeratorPermission] | None = None
    model_config = ConfigDict(from_attributes=True)