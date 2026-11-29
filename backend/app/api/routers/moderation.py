from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_role
from app.core.roles import UserRole
from app.core.trust import TrustEvent
from app.db.session import get_db
from app.models.review import Review
from app.schemas.review import ReviewRead
from app.services.trust_service import apply_trust_event

router = APIRouter(prefix="/moderation", tags=["moderation"], dependencies=[Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN))])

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
        
        apply_trust_event(db=db, user_id=review.user_id, event_type=TrustEvent.REVIEW_APPROVED, source_id=str(review.id))
        
        db.commit()
        db.refresh(review)
        
        return review
    
    except Exception:
        db.rollback()
        raise
    

@router.post("/reviews/{review_id}/reject", response_model=ReviewRead)
def reject_review(review_id: int, db: Session = Depends(get_db)):
    try:
        review = db.scalar(select(Review).where(Review.id == review_id).with_for_update())
        
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
        
        if review.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Review is not pending")
        
        review.status = "rejected"
                
        apply_trust_event(db=db, user_id=review.user_id, event_type=TrustEvent.REVIEW_APPROVED, source_id=str(review.id))
                
        db.commit()
        db.refresh(review)
                
        return review
    
    except Exception:
        db.rollback()
        raise
    