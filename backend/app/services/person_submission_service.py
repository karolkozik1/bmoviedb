from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.person import Person
from app.models.person_submission import PersonSubmission
from app.schemas.person_submission import PersonSubmissionCreate

class PersonSubmisssionError(Exception):
    pass

class PersonSubmissionConflict(PersonSubmisssionError):
    pass

def _same_name(model, first_name: str, last_name: str):
    return (func.lower(model.first_name) == first_name.lower(),
            func.lower(model.last_name) == last_name.lower())
    
