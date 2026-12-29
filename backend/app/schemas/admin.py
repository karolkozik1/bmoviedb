from pydantic import BaseModel, ConfigDict

from app.core.roles import UserRole
from app.schemas.user import UserRead

class UserRoleUpdate(BaseModel):
    role: UserRole
        
class AdminUserRead(UserRead):
    model_config = ConfigDict(from_attributes=True)