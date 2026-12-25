from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_role, get_current_user
from app.core.roles import UserRole
from app.core.trust import TrustEvent
from app.db.session import get_db
from app.models.user import User
from app.models.review import Review
from app.schemas.movie import MovieRead
from app.schemas.review import ReviewRead
from app.schemas.moderation import ModerationReject
from app.schemas.movie_correction import CorrectionRead
from app.services.trust_service import apply_trust_event
from app.services import moderation_service
from app.services import movie_correction_service as correction_service

router = APIRouter(prefix="/moderation", tags=["moderation"], dependencies=[Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN))])

@router.get("/movies/pending", response_model=list[MovieRead])
def get_pending_movies(db: Session = Depends(get_db)):
    return moderation_service.get_pending_movies(db)

@router.get("/movies/{movie_id}", response_model=MovieRead)
def get_movie_for_moderation(movie_id: int, db: Session = Depends(get_db)):
    movie = moderation_service.get_movie_for_moderation(db=db, movie_id=movie_id)
    
    if movie is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    return movie

@router.post("/movies/{movie_id}/approve", response_model=MovieRead)
def approve_movie(movie_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        existing = moderation_service.get_movie_for_moderation(db=db, movie_id=movie_id)
        if existing is not None and existing.status != "pending":
            raise moderation_service.InvalidMovieStatusError("Movie is not pending")
        return moderation_service.approve_movie(db=db, movie_id=movie_id, moderator_id=current_user.id)
    except moderation_service.MovieNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except moderation_service.InvalidMovieStatusError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error

@router.post("/movies/{movie_id}/reject", response_model=MovieRead)
def reject_movie(movie_id: int, data: ModerationReject, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return moderation_service.reject_movie(db=db, movie_id=movie_id, moderator_id=current_user.id, reason=data.reason)
    except moderation_service.MovieNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except moderation_service.InvalidMovieStatusError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error

@router.get("/reviews/pending", response_model=list[ReviewRead])
def get_pending_reviews(db: Session = Depends(get_db)):
    statement = (select(Review).where(Review.status == "pending").order_by(Review.created_at))
    return list(db.scalars(statement).all())

@router.post("/reviews/{review_id}/approve", response_model=ReviewRead)
def approve_review(review_id: int, db: Session = Depends(get_db)):
    try:
        review = db.scalar(select(Review).where(Review.id == review_id).with_for_update())
        
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
        
        if review.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Review is not pending")
        
        review.status = "approved"
        review.rejection_reason = None
        
        apply_trust_event(db=db, user_id=review.user_id, event_type=TrustEvent.REVIEW_APPROVED, source_id=str(review.id))
        
        db.commit()
        db.refresh(review)
        
        return review
    
    except Exception:
        db.rollback()
        raise
    

@router.post("/reviews/{review_id}/reject", response_model=ReviewRead)
def reject_review(review_id: int, data: ModerationReject, db: Session = Depends(get_db)):
    try:
        review = db.scalar(select(Review).where(Review.id == review_id).with_for_update())
        
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
        
        if review.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Review is not pending")
        
        review.status = "rejected"
        review.rejection_reason = data.reason

        db.commit()
        db.refresh(review)
                
        return review
    
    except Exception:
        db.rollback()
        raise
    
    
@router.get("/corrections/pending", response_model=list[CorrectionRead])
def get_pending_corrections(db: Session = Depends(get_db)):
    return [correction_service.serialize(c) for c in correction_service.list_corrections(db, pending_only=True)]

@router.post("/corrections/{correction_id}/approve", response_model=CorrectionRead)
def approve_correction(correction_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return correction_service.serialize(correction_service.decide(db, correction_id, user.id, approve=True))
    except correction_service.CorrectionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except correction_service.CorrectionError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    

@router.post("/corrections/{correction_id}/reject", response_model=CorrectionRead)
def reject_correction(correction_id: int, data: ModerationReject, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return correction_service.serialize(correction_service.decide(db, correction_id, user.id, approve=False, reason=data.reason))
    except correction_service.CorrectionConflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except correction_service.CorrectionError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    