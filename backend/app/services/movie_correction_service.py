from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.trust import TrustEvent
from app.models.genre import Genre
from app.models.movie import Movie
from app.models.movie_correction import MovieCorrection
from app.services.trust_service import apply_trust_event

class CorrectionError(Exception):
    pass

class CorrectionConflict(CorrectionError):
    pass

ALLOWED_FIELDS = {"title", "original_title", "description", "release_year", "duration_minutes", "genre_ids"}

def current_value(movie: Movie, field: str):
    if field == "genre_ids":
        return sorted(g.id for g in movie.genres)
    return getattr(movie, field)

def serialize(correction: MovieCorrection) -> dict:
    return {
        "id": correction.id, "movie_id": correction.movie_id,
        "user_id": correction.user_id, "reviewer_id": correction.reviewer_id,
        "proposed_changes": correction.proposed_changes, "original_values": correction.original_values,
        "status": correction.status, "rejection_reason": correction.rejection_reason,
        "created_at": correction.created_at, "reviewed_at": correction.reviewed_at,
        "author_username": correction.author.username if correction.author else None,
        "movie_title": correction.movie.title if correction.movie else None,
    }
    
def list_corrections(db: Session, *, user_id: int | None = None, pending_only: bool = False) -> list[MovieCorrection]:
    statement = select(MovieCorrection).options(
        selectinload(MovieCorrection.author), selectinload(MovieCorrection.movie)
    ).order_by(MovieCorrection.created_at.desc(), MovieCorrection.id.desc())
    if user_id is not None:
        statement = statement.where(MovieCorrection.user_id == user_id)
    if pending_only:
        statement = statement.where(MovieCorrection.status == "pending")
    return list(db.scalars(statement).all())

def propose(db: Session, movie_id: int, user_id: int, changes: dict) -> MovieCorrection:
    movie = db.scalar(select(Movie).where(Movie.id == movie_id).options(selectinload(Movie.genres)))
    if movie is None or movie.status != "approved" or not movie.is_active:
        raise CorrectionError("Only published movies can be corrected")
    if not changes or not set(changes).issubset(ALLOWED_FIELDS):
        raise CorrectionError("Invalid changes")
    if "genre_ids" in changes:
        ids = set(changes["genre_ids"])
        existing_ids = set(db.scalars(select(Genre.id).where(Genre.id.in_(ids))).all()) if ids else set()
        if ids != existing_ids:
            raise CorrectionError("Unknown genre IDs")
    original_values = {field: current_value(movie, field) for field in changes}
    proposed = {**changes}
    if "genre_ids" in proposed:
        proposed["genre_ids"] = sorted(proposed["genre_ids"])
    if proposed == original_values:
        raise CorrectionError("No changes to propose")
    existing = db.scalar(select(MovieCorrection.id).where(
        MovieCorrection.movie_id == movie_id, MovieCorrection.user_id == user_id,
        MovieCorrection.status == "pending"))
    if existing is not None:
        raise CorrectionConflict("You already have a pending correction for this movie")
    correction = MovieCorrection(movie_id=movie_id, user_id=user_id,
                                 proposed_changes=proposed, original_values=original_values)
    db.add(correction)
    db.commit()
    return db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction.id)
                     .options(selectinload(MovieCorrection.author), selectinload(MovieCorrection.movie)))
    
def decide(db: Session, correction_id: int, reviewer_id: int, *, approve: bool, reason: str | None = None) -> MovieCorrection:
    try:
        correction = db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction_id).with_for_update())
        if correction is None:
            raise CorrectionError("Correction not found")
        if correction.status != "pending":
            raise CorrectionConflict("Correction has already been processed")
        if correction.user_id == reviewer_id:
            raise CorrectionConflict("You cannot moderate your own correction")
        if approve:
            movie = db.scalar(select(Movie).where(Movie.id == correction.movie_id)
                              .options(selectinload(Movie.genres)).with_for_update())
            if movie is None or movie.status != "approved" or not movie.is_active:
                raise CorrectionConflict("Movie is no longer published")
            for field, initial in correction.original_values.items():
                if current_value(movie, field) != initial:
                    raise CorrectionConflict("Movie changed since submission; reject this correction and request a new proposal")
            for field, value in correction.proposed_changes.items():
                if field == "genre_ids":
                    genres = list(db.scalars(select(Genre).where(Genre.id.in_(value))).all()) if value else []
                    if len(genres) != len(value):
                        raise CorrectionConflict("Proposed genres no longer exist")
                    movie.genres = genres
                else:
                    setattr(movie, field, value)
            correction.status = "approved"
            apply_trust_event(db, correction.user_id, TrustEvent.CORRECTION_APPROVED, str(correction.id))
        else:
            if not reason or not 10 <= len(reason.strip()) <= 1000:
                raise CorrectionError("Reason must contain 10-1000 characters")
            correction.status = "rejected"
            correction.rejection_reason = reason.strip()
        correction.reviewer_id = reviewer_id
        correction.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        return db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction_id)
                         .options(selectinload(MovieCorrection.author), selectinload(MovieCorrection.movie)))
    except Exception:
        db.rollback()
        raise
##figure out what is causing these errors above