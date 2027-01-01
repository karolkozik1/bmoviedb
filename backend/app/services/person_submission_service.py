from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.person import Person
from app.models.person_submission import PersonSubmission
from app.schemas.person_submission import PersonSubmissionCreate

class PersonSubmissionError(Exception):
    pass

class PersonSubmissionConflict(PersonSubmissionError):
    pass

def _same_name(model, first_name: str, last_name: str):
    return (func.lower(model.first_name) == first_name.lower(),
            func.lower(model.last_name) == last_name.lower())
    
def submit(db: Session, user_id: int, data: PersonSubmissionCreate) -> PersonSubmission:
    if db.scalar(select(Person.id).where(*_same_name(Person, data.first_name, data.last_name)).limit(1)) is not None:
        raise PersonSubmissionConflict("A person with this name already exists. Search the catalogue before submitting.")
    if db.scalar(select(PersonSubmission.id).where(
        *_same_name(PersonSubmission, data.first_name, data.last_name), 
        PersonSubmission.status == "pending").limit(1)) is not None:
        raise PersonSubmissionConflict("An identical submission is already awaiting moderation")
    item = PersonSubmission(user_id=user_id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

def list_submissions(db: Session, *, user_id: int | None = None, pending_only: bool = False) -> list[PersonSubmission]:
    statement = select(PersonSubmission)
    if user_id is not None:
        statement = statement.where(PersonSubmission.user_id == user_id)
    if pending_only:
        statement = statement.where(PersonSubmission.status == "pending")
    return list(db.scalars(statement.order_by(PersonSubmission.created_at.desc(), PersonSubmission.id.desc())).all())


def decide(db: Session, submission_id: int, reviewer_id: int, *, approve: bool, reason: str | None = None) -> PersonSubmission:
    try:
        item = db.scalar(select(PersonSubmission).where(PersonSubmission.id == submission_id).with_for_update())
        if item is None:
            raise PersonSubmissionError("Submission not found")
        if item.status != "pending":
            raise PersonSubmissionError("Submission has already been reviewed")
        if item.user_id == reviewer_id:
            raise PersonSubmissionError("You cannot moderate your own submission")
        if approve:
            # Recheck catalog after proposal submitted to prevent duplicate on approval.
            if db.scalar(select(Person.id).where(*_same_name(Person, item.first_name, item.last_name)).limit(1)) is not None:
                raise PersonSubmissionConflict("Person already exists in catalogue.")
            person = Person(first_name=item.first_name, last_name=item.last_name, 
                            birth_date=item.birth_date, death_date=item.death_date, 
                            biography=item.biography)
            db.add(person)
            db.flush()
            item.created_person_id = person.id
            item.status = "approved"
            item.rejection_reason = None
        else:
            if reason is None or not 10 <= len(reason.strip()) <= 1000:
                raise PersonSubmissionError("Rejection reason must have 10-1000 characters")
            item.status = "rejected"
            item.rejection_reason = reason.strip()
        item.reviewer_id = reviewer_id
        item.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(item)
        return item
    except Exception:
        db.rollback()
        raise
    
    
def serialize(item: PersonSubmission) -> dict:
    return {
        "id": item.id,"user_id": item.user_id,
        "reviewer_id": item.reviewer_id, "created_person_id": item.created_person_id,
        "first_name": item.first_name, "last_name": item.last_name,
        "birth_date": item.birth_date, "death_date": item.death_date,
        "biography": item.biography, "status": item.status,
        "rejection_reason": item.rejection_reason, "created_at": item.created_at, 
        "reviewed_at": item.reviewed_at,
        "author_username": item.author.username if item.author else None,
    }