from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.moderator_permissions import ModeratorPermission
from app.models.user import User

class AdminOperationError(Exception):
    pass

class UserNotFoundError(AdminOperationError):
    pass

class RoleChangeForbiddenError(AdminOperationError):
    pass

def get_all_users(db: Session, skip: int = 0, limit: int = 30) -> list[User]:
    statement = select(User).order_by(User.id).offset(skip).limit(limit)
    return list(db.scalars(statement).all())

def get_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)

def update_user_role(db: Session, target_user_id: int, new_role: UserRole, admin_user_id: int) -> User:
    try:
        if db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(420001)"))
        user = db.scalar(select(User).where(User.id == target_user_id).with_for_update())
        
        if user is None:
            raise UserNotFoundError("User not found")
        
        if user.id == admin_user_id:
            raise RoleChangeForbiddenError("Cannot change role of an active user")
        
        if user.role == new_role.value:
            return user
        
        if user.role == UserRole.ADMIN.value:
            administrators = db. scalars(select(User).where(User.role == UserRole.ADMIN.value, User.is_active.is_(True))).all()
            
            if len(administrators) <= 1:
                raise RoleChangeForbiddenError("Cannot demote last remaining administrator")
        
        user.role = new_role.value
        if new_role == UserRole.MODERATOR:
            # Newly promoted moderators have no rights until the admin grants them
            user.moderator_permissions = []
        else:
            user.moderator_permissions = None
        
        db.commit()
        db.refresh(user)
        
        return user
    
    except Exception:
        db.rollback()
        raise
    

def update_moderator_permissions(db: Session, target_user_id: int, permissions: list[ModeratorPermission]) -> User:
    user = db.scalar(select(User).where(User.id == target_user_id).with_for_update())
    try:
        if user is None:
            raise UserNotFoundError("User not found")
        if user.role != UserRole.MODERATOR.value:
            raise RoleChangeForbiddenError("Permissions can only be assigned to moderators")
        values = [permission.value for permission in permissions]
        if len(values) != len(set(values)):
            raise RoleChangeForbiddenError("Duplicate moderator permissions")
        user.moderator_permissions = sorted(values)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise
    