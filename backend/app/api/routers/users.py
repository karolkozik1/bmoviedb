from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.dependencies.auth import get_current_user
from app.core.security import verify_password
from app.core.rate_limit import limiter
from app.models.user import User
from app.schemas.user import UserRead, UserUpdate, UserEmailUpdate, UserPasswordUpdate
from app.schemas.movie import MovieRead
from app.schemas.watchlist import WatchlistItemRead
from app.schemas.trust import TrustHistoryRead, TrustSummaryRead
from app.services import user_service, movie_service, watchlist_service, trust_service

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.patch("/me", response_model=UserRead)
@limiter.limit("10/hour")
def update_me(request: Request, user_data: UserUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if user_data.username and user_service.username_used_by_another_user(db, user_data.username, current_user.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already taken")
    
    updated_user = user_service.update_user(db, current_user, user_data)
    return updated_user

@router.patch("/me/email", response_model=UserRead)
@limiter.limit("5/hour")
def change_my_email(request: Request, data: UserEmailUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid password")
    
    new_email = str(data.new_email).strip().lower()
    
    if current_user.email.lower() == new_email:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="New email is the same as current email")
    
    if user_service.email_used_by_another_user(db, new_email, current_user.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    
    try:
        return user_service.change_user_email(db=db, user=current_user, new_email=new_email)
    except user_service.EmailAlreadyUsedError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error

@router.patch("/me/password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("5/hour")
def change_my_password(request: Request, data: UserPasswordUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid current password")
    
    if verify_password(data.new_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="New password must be different")
    
    user_service.change_user_password(db=db, user=current_user, new_password=data.new_password)

@router.post("/me/watchlist/{movie_id}", response_model=WatchlistItemRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("25/minute")
def add_to_watchlist(request: Request, movie_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    movie = movie_service.get_movie_by_id(db, movie_id, approved_only=True)
    if not movie:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    
    existing_entry = watchlist_service.get_watchlist_entry(db, current_user.id, movie_id)
    if existing_entry:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Movie already in watchlist")
    
    watchlist_entry = watchlist_service.add_to_watchlist(db, current_user.id, movie_id)
    return watchlist_entry

@router.get("/me/watchlist", response_model=list[WatchlistItemRead])
def get_watchlist(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    watchlist_entries = watchlist_service.get_user_watchlist(db, current_user.id)
    return watchlist_entries

@router.delete("/me/watchlist/{movie_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(movie_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    watchlist_entry = watchlist_service.get_watchlist_entry(db, current_user.id, movie_id)
    if not watchlist_entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found in watchlist")
    
    watchlist_service.remove_from_watchlist(db, watchlist_entry)
    return None

@router.get("/me/trust/", response_model=TrustSummaryRead)
def get_my_trust(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return trust_service.get_user_trust_summary(current_user)

@router.get("/me/trust/history", response_model=list[TrustHistoryRead])
def get_my_trust_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return trust_service.get_trust_history(db=db, user_id=current_user.id)

@router.get("/me/submissions", response_model=list[MovieRead])
def get_my_submissions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return movie_service.get_movies_submitted_by_user(db=db, user_id=current_user.id)
