from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_role
from app.core.roles import UserRole
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import AdminUserRead, UserRoleUpdate
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(UserRole.ADMIN))])

@router.get("/users", response_model=list[AdminUserRead])
def get_users(skip: int = Query(default=0, ge=0), limit: int = Query(default=30, ge=1, le=100), db: Session = Depends(get_db)):
    return admin_service.get_all_users(db, skip=skip, limit=limit)

@router.get("/users/{user_id}", response_model=AdminUserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = admin_service.get_user(db, user_id)
    
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    
    return user

@router.patch("/users/{user_id}/role", response_model=AdminUserRead)
def change_user_role(user_id: int, role_data: UserRoleUpdate, current_admin: User = Depends(require_role(UserRole.ADMIN)), db: Session = Depends(get_db)):
    try:
        return admin_service.update_user_role(db=db, target_user_id=user_id, new_role=role_data.role, admin_user_id=current_admin.id)
    
    except admin_service.UserNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    
    except admin_service.RoleChangeForbiddenError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error)) from error
    