from datetime import datetime
from enum import Enum
from app.core.roles import UserRole

from pydantic import BaseModel, ConfigDict, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=255)
    
class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    username: str
    role: UserRole
    trust_score: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=255)
    model_config = ConfigDict(extra="forbid")

class UserEmailUpdate(BaseModel):
    new_email: EmailStr
    current_password: str = Field(min_length=8, max_length=255)
    
    
class UserPasswordUpdate(BaseModel):
    current_password: str = Field(min_length=8, max_length=255)
    new_password: str = Field(min_length=8, max_length=255)

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=255)
    
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"