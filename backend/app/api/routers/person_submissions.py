from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, require_role, require_trusted_user
from app.core.rate_limit import limiter
from app.core.roles import UserRole
from app.db.session import get_db
from app.models.user import User
from app.schemas.moderation import ModerationReject
from app.schemas.person_submission import PersonSubmissionCreate, PersonSubmissionRead
from app.services import person_submission_service as service

router = APIRouter(tags=["person-submissions"])

@router.post("/people/submissions", response_model=PersonSubmissionRead, status_code=201)
@limiter.limit("5/hour")
def submit_person(request: Request, body: PersonSubmissionCreate,
                  user: User = Depends(require_trusted_user), db: Session = Depends(get_db)):
    try:
        return service.serialize(service.submit(db, user.id, body))
    except service.PersonSubmissionConflict as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    
@router.get("/users/me/person-submissions", response_model=list[PersonSubmissionRead])
def my_person_submissions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [service.serialize(item) for item in service.list_submissions(db, user_id=user.id)]

moderator = Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN))


@router.get("/moderation/people/pending", response_model=list[PersonSubmissionRead], dependencies=[moderator])
def pending_people(db: Session = Depends(get_db)):
    return [service.serialize(item) for item in service.list_submissions(db, pending_only=True)]


@router.post("/moderation/people/{submission_id}/approve", response_model=PersonSubmissionRead, dependencies=[moderator])
def approve_person(submission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return service.serialize(service.decide(db, submission_id, user.id, approve=True))
    except service.PersonSubmissionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except service.PersonSubmissionError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    
    
@router.post("/moderation/people/{submission_id}/reject", response_model=PersonSubmissionRead, dependencies=[moderator])
def reject_person(submission_id: int, body: ModerationReject, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return service.serialize(service.decide(db, submission_id, user.id, approve=False, reason=body.reason))
    except service.PersonSubmissionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except service.PersonSubmissionError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    