import jwt

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.core.trust import TRUSTED_USER_THRESHOLD
from app.core.roles import UserRole
from app.core.moderator_permissions import ModeratorPermission, effective_permissions
from app.db.session import get_db
from app.models.user import User


bearer_scheme = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme), db: Session = Depends(get_db)) -> User:
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")
    
    return user

def require_role (*allowed_roles: UserRole) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in {role.value for role in allowed_roles}:
            raise HTTPException (status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user
    return dependency

def require_moderator_permission(permission: ModeratorPermission) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if permission.value not in  effective_permissions(current_user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Moderator permission required: "+ permission.value)
        return current_user
    return dependency

def require_any_moderator_permission(*permissions: ModeratorPermission) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if not any(permission.value in effective_permissions(current_user) for permission in permissions):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Moderator permission required")
        return current_user
    return dependency

def require_trusted_user (current_user: User = Depends(get_current_user)) -> User:
    if current_user.role in ("admin", "moderator"):
        return current_user
    if current_user.trust_score < TRUSTED_USER_THRESHOLD:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=("Insufficient trust score. At least 300 trust points required."))
    return current_user
