from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, Field

class ReviewCreate(BaseModel):
    rating_id: int
    content: str | None = Field(default=None, min_length=10, max_length=5000)

class ReviewUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=10, max_length=5000)

class ReviewRead(BaseModel):
    id: int
    user_id: int
    author_username: str = Field(validation_alias=AliasPath("user", "username"))
    movie_id: int
    rating_id: int
    rating: int = Field(validation_alias=AliasPath("rating", "rating"))
    content: str | None
    status: str
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
    
class ReviewPublicRead(BaseModel):
    id: int
    user_id: int
    author_username: str = Field(validation_alias=AliasPath("user", "username"))
    movie_id: int
    rating_id: int
    rating: int = Field(validation_alias=AliasPath("rating", "rating"))
    content: str | None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)