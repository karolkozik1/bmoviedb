from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, require_trusted_user
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.movie_correction import CorrectionCreate, CorrectionRead
from app.services import movie_correction_service as service

router = APIRouter(tags=["corrections"])


@router.post("/movies/{movie_id}/corrections", response_model=CorrectionRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
def propose_correction(request: Request, movie_id: int, body: CorrectionCreate,
                       user: User =  Depends(require_trusted_user), db: Session = Depends(get_db)):
    try:
        return service.serialize(service.propose(db, movie_id, user.id, body.changes.model_dump(exclude_unset=True)))
    except service.CorrectionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except service.CorrectionError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    
    
@router.get("/users/me/corrections", response_model=list[CorrectionRead])
def my_corrections(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [service.serialize(item) for item in service.list_corrections(db, user_id=user.id)]
