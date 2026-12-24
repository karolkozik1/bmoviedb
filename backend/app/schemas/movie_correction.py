from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class CorrectionChanges(BaseModel):
    model_config =  ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    original_title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    release_year: int | None = Field(default=None, ge=1800, le=2100)
    duration_minutes: int | None = Field(default=None, gt=0, le=60000)
    genre_ids: list[int] | None = Field(default=None, max_length=100)
    
    @model_validator(mode="after")
    def validate_changes(self):
        data = self.model_dump(exclude_unset=True)
        if not data:
            raise ValueError("At least one changed field is required")
        if "title" in data and (not isinstance(self.title, str) or not self.title.strip()):
            raise ValueError("Title must not be empty")
        if self.genre_ids is not None and (any(i <= 0 for i in self.genre_ids) or len(self.genre_ids) != len(set(self.genre_ids))):
            raise ValueError("Genre IDs must be positive and unique")
        return self
    
class CorrectionCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    changes: CorrectionChanges
    
class CorrectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    movie_id: int
    user_id: int
    reviewer_id: int | None
    proposed_changes: dict
    original_values: dict
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None
    author_username: str | None = None
    movie_title: str | None = None
    