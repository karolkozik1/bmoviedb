from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PersonSubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: str = Field(min_length=2, max_length=100)
    last_name: str = Field(min_length=2, max_length=100)
    birth_date: date | None = None
    death_date: date | None = None
    biography: str | None = Field(default=None, max_length=20000)
    
    @model_validator(mode="after")
    def validate_person(self):
        self.first_name = self.first_name.strip()
        self.last_name = self.last_name.strip()
        if len(self.first_name) < 2 or len(self.last_name) < 2:
            raise ValueError("Name must contain at least two non-whitespace characters")
        if self.birth_date and self.death_date and self.death_date < self.birth_date:
            raise ValueError("Date of death cannot precede date of birth")
        return self
    
    
class PersonSubmissionRead(PersonSubmissionCreate):
    id: int
    user_id: int
    reviewer_id: int | None
    created_person_id: int | None
    author_username: str | None = None
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None