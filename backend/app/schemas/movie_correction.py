from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class CreditProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    person_id: int = Field(gt=0)
    role: str = Field(min_length=2, max_length=50)

class CorrectionChanges(BaseModel):
    model_config =  ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    original_title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    release_year: int | None = Field(default=None, ge=1800, le=2100)
    duration_minutes: int | None = Field(default=None, gt=0, le=60000)
    genre_ids: list[int] | None = Field(default=None, max_length=100)
    people_roles: list["CreditProposal"] | None = Field(default=None, max_length=200)
    
    @model_validator(mode="after")
    def validate_changes(self):
        data = self.model_dump(exclude_unset=True)
        if not data:
            raise ValueError("At least one changed field is required")
        if "title" in data and (not isinstance(self.title, str) or not self.title.strip()):
            raise ValueError("Title must not be empty")
        if self.genre_ids is not None and (any(i <= 0 for i in self.genre_ids) or len(self.genre_ids) != len(set(self.genre_ids))):
            raise ValueError("Genre IDs must be positive and unique")
        if self.people_roles is not None:
            pairs = [(r.person_id, r.role.strip()) for r in self.people_roles]
            if any(not role for _, role in pairs) or len(pairs) != len(set(pairs)):
                raise ValueError("Credit entries must be unique and have a non empty role")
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
    