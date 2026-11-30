from pydantic import BaseModel, Field

class ModerationReject(BaseModel):
    reason: str = Field(min_length=10, max_length=1000)