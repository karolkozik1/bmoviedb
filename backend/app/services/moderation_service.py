from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.trust import TrustEvent
from app.models.movie import Movie
from app.models.movie_person import MoviePerson
from app.services.trust_service import apply_trust_event

class ModerationError(Exception):
    pass

class MovieNotFoundError(ModerationError):
    pass

class InvalidMovieStatusError(ModerationError):
    pass

def get_pending_movies(db: Session) -> list[Movie]:
    statement = (select(Movie).where(Movie.status == "pending")
                 .options(
                     selectinload(Movie.genres),
                     selectinload(Movie.people_roles)
                     .selectinload(MoviePerson.person))
                 .order_by(Movie.created_at)
                 )
    return list(db.scalars(statement).all())

def get_movie_for_moderation(db: Session, movie_id: int) -> Movie | None:
    statement = (select(Movie).where(Movie.id == movie_id)
                 .options(
                     selectinload(Movie.genres),
                     selectinload(Movie.people_roles)
                     .selectinload(MoviePerson.person))
                 )
    return db.scalar(statement)

def approve_movie(db: Session, movie_id: int, moderator_id: int) -> Movie:
    try:
        movie = db.scalar(select(Movie).where(Movie.id == movie_id).with_for_update())
        if movie is None:
            raise MovieNotFoundError("Movie not found")
        
        # Legacy approved records did not have an author or trust history.
        # Keep them stable instead of treating a read-only legacy record as a new award.
        if movie.status == "approved" and movie.created_by_user_id is None:
            db.commit()
            moderated_movie = get_movie_for_moderation(db, movie_id)
            if moderated_movie is None:
                raise MovieNotFoundError("Movie not found")
            return moderated_movie

        if movie.status != "pending":
            raise InvalidMovieStatusError("Movie is not pending")
        
        movie.status = "approved"
        movie.approved_by_user_id = moderator_id
        movie.approved_at = datetime.now(timezone.utc)
        movie.rejection_reason = None
        
        if movie.created_by_user_id is not None:
            try:
                apply_trust_event(db=db, user_id=movie.created_by_user_id, event_type=TrustEvent.MOVIE_APPROVED, source_id=str(movie.id))
            except Exception as error:
                db.rollback()
                raise ValueError("Simulated trust error") from error
        db.commit()
        moderated_movie = get_movie_for_moderation(db, movie_id)
        if moderated_movie is None:
            raise MovieNotFoundError("Movie not found")
        return moderated_movie
    
    except Exception:
        db.rollback()
        raise
    
def reject_movie(db: Session, movie_id: int, moderator_id: int, reason: str) -> Movie:
    try:
        movie = db.scalar(select(Movie).where(Movie.id == movie_id).with_for_update())
        
        if movie is None:
            raise MovieNotFoundError("Movie not found")
        
        if movie.status != "pending":
            raise InvalidMovieStatusError("Movie is not pending")
        
        movie.status = "rejected"
        movie.approved_by_user_id = None
        movie.approved_at = None
        movie.rejection_reason = reason
        
        if movie.created_by_user_id is not None:
            try:
                apply_trust_event(db=db, user_id=movie.created_by_user_id, event_type=TrustEvent.MOVIE_REJECTED, source_id=str(movie.id))
            except Exception as error:
                db.rollback()
                raise ValueError("Simulated trust error") from error
        db.commit()
        moderated_movie = get_movie_for_moderation(db, movie_id)
        if moderated_movie is None:
            raise MovieNotFoundError("Movie not found")
        return moderated_movie
    
    except Exception:
        db.rollback()
        raise