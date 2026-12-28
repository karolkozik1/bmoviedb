from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.trust import TrustEvent
from app.models.genre import Genre
from app.models.movie import Movie
from app.models.movie_correction import MovieCorrection
from app.models.movie_person import MoviePerson
from app.models.person import Person
from app.services.trust_service import apply_trust_event

class CorrectionError(Exception):
    pass

class CorrectionConflict(CorrectionError):
    pass

ALLOWED_FIELDS = {"title", "original_title", "description", "release_year", "duration_minutes", "genre_ids", "people_roles"}

def current_value(movie: Movie, field: str):
    if field == "genre_ids":
        return sorted(g.id for g in movie.genres)
    if field == "people_roles":
        return sorted([{"person_id": item.person_id, "role": item.role} for item in movie.people_roles], 
                      key=lambda item: (item["person_id"], item["role"]))
    return getattr(movie, field)

def _validate_text(field: str, value, *, allow_none: bool = False, max_length: int | None = None) -> str | None:
    if value is None:
        if allow_none:
            return None
        raise CorrectionError(f"{field} must not be null")
    if not isinstance(value, str):
        raise CorrectionError(f"{field} must be a string")
    if field == "title" and not value.strip():
        raise CorrectionError("Title must not be empty")
    if max_length is not None and len(value) > max_length:
        raise CorrectionError(f"{field} is too long")
    return value.strip() if field in {"title", "original_title"} else value

def _validate_integer(field: str, value, minimum: int, maximum: int) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise CorrectionError(f"{field} must be an integer")
    if not minimum <= value <= maximum:
        raise CorrectionError(f"{field} must be between {minimum} and {maximum}")
    return value

def normalize_changes(changes: dict) -> dict:
    if not isinstance(changes, dict):
        raise CorrectionError("Invalid changes")
    if not changes or not set(changes).issubset(ALLOWED_FIELDS):
        raise CorrectionError("Invalid changes")

    normalized = {}
    for field, value in changes.items():
        if field == "title":
            normalized[field] = _validate_text(field, value, max_length=200)
        elif field == "original_title":
            normalized[field] = _validate_text(field, value, allow_none=True, max_length=200)
        elif field == "description":
            normalized[field] = _validate_text(field, value, allow_none=True, max_length=20000)
        elif field == "release_year":
            normalized[field] = _validate_integer(field, value, 1800, 2100)
        elif field == "duration_minutes":
            normalized[field] = _validate_integer(field, value, 1, 60000)
        elif field == "genre_ids":
            if not isinstance(value, list):
                raise CorrectionError("genre_ids must be a list")
            if len(value) > 100:
                raise CorrectionError("genre_ids is too long")
            if any(isinstance(item, bool) or not isinstance(item, int) or item <= 0 for item in value):
                raise CorrectionError("Genre IDs must be positive integers")
            if len(value) != len(set(value)):
                raise CorrectionError("Genre IDs must be unique")
            normalized[field] = sorted(value)
        elif field == "people_roles":
            if not isinstance(value, list) or len(value) > 200:
                raise CorrectionError("people_roes must be a  list of at most 200 credits")
            credits = []
            for item in value:
                if not isinstance(item, dict) or set(item) != {"person_id", "role"}:
                    raise CorrectionError("Invalid credit entry")
                person_id, role = item["person_id"], item["role"]
                if isinstance(person_id, bool) or not isinstance(person_id, int) or person_id <= 0:
                    raise CorrectionError("Invalid person ID")
                if not isinstance(role, str) or not 2 <= len(role.strip()) <= 50:
                    raise CorrectionError("Invalid credit role")
                credits.append([{"person_id": person_id, "role": role.strip()}])
                pairs = [(item["person_id"], item["role"]) for item in credits]
                if len(pairs) != len(set(pairs)):
                    raise CorrectionError("Duplicate credit entries")
                normalized[field] = sorted(credits, key=lambda item: (item["person_id"], item["role"]))                
    return normalized

def serialize(correction: MovieCorrection) -> dict:
    author = getattr(correction, "author", None)
    movie = getattr(correction, "movie", None)
    return {
        "id": correction.id, "movie_id": correction.movie_id,
        "user_id": correction.user_id, "reviewer_id": correction.reviewer_id,
        "proposed_changes": correction.proposed_changes, "original_values": correction.original_values,
        "status": correction.status, "rejection_reason": correction.rejection_reason,
        "created_at": correction.created_at, "reviewed_at": correction.reviewed_at,
        "author_username": author.username if author else None,
        "movie_title": movie.title if movie else None,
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
    try:
        proposed = normalize_changes(changes)
        movie = db.scalar(select(Movie).where(Movie.id == movie_id).options(selectinload(Movie.genres), selectinload(Movie.people_roles)))
        if movie is None or movie.status != "approved" or not movie.is_active:
            raise CorrectionError("Only published movies can be corrected")
        if "genre_ids" in proposed:
            ids = set(proposed["genre_ids"])
            existing_ids = set(db.scalars(select(Genre.id).where(Genre.id.in_(ids))).all()) if ids else set()
            if ids != existing_ids:
                raise CorrectionError("Unknown genre IDs")
            if "people_roles" in proposed:
                person_ids = {item["person_id"] for item in proposed["people_roles"]}
                valid_ids = set(db.scalars(select(Person.id).where(Person.id.in_(person_ids))).all()) if person_ids else set()
                if valid_ids != person_ids:
                    raise CorrectionError("Unknown person IDs")
        original_values = {field: current_value(movie, field) for field in proposed}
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
        result = db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction.id)
                           .options(selectinload(MovieCorrection.author), selectinload(MovieCorrection.movie)))
        if result is None:
            raise CorrectionError("Correction could not be loaded")
        return result
    except Exception:
        db.rollback()
        raise
    
def decide(db: Session, correction_id: int, reviewer_id: int, *, approve: bool, reason: str | None = None) -> MovieCorrection:
    try:
        if not isinstance(approve, bool):
            raise CorrectionError("Invalid moderation decision")
        correction = db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction_id).with_for_update())
        if correction is None:
            raise CorrectionError("Correction not found")
        if correction.user_id == reviewer_id:
            raise CorrectionConflict("You cannot moderate your own correction")
        if correction.status != "pending":
            raise CorrectionConflict("Correction has already been processed")
        if approve:
            if not isinstance(correction.proposed_changes, dict) or not isinstance(correction.original_values, dict):
                raise CorrectionConflict("Correction contains invalid changes")
            try:
                proposed = normalize_changes(correction.proposed_changes)
            except CorrectionError as error:
                raise CorrectionConflict(str(error)) from error
            if set(proposed) != set(correction.original_values):
                raise CorrectionConflict("Correction contains inconsistent original values")
            movie = db.scalar(select(Movie).where(Movie.id == correction.movie_id)
                              .options(selectinload(Movie.genres), selectinload(Movie.people_roles)).with_for_update())
            if movie is None or movie.status != "approved" or not movie.is_active:
                raise CorrectionConflict("Movie is no longer published")
            for field, initial in correction.original_values.items():
                if field not in ALLOWED_FIELDS:
                    raise CorrectionConflict("Correction contains invalid changes")
                if field == {"genre_ids", "people_roles"}:
                    if not isinstance(initial, list):
                        raise CorrectionConflict("Correction contains invalid original values")
                    if field == "people_roles":
                        initial_value = sorted(initial, key=lambda item: (item["person_id"], item["role"]))
                    else:
                        initial_value = sorted(initial)
                else:
                    initial_value = initial
                if current_value(movie, field) != initial_value:
                    raise CorrectionConflict("Movie changed since submission; reject this correction and request a new proposal")
            for field, value in proposed.items():
                if field == "genre_ids":
                    genres = list(db.scalars(select(Genre).where(Genre.id.in_(value))).all()) if value else []
                    if len(genres) != len(value):
                        raise CorrectionConflict("Proposed genres no longer exist")
                    movie.genres = genres
                elif field == "people_roles":
                    ids = {item["person_id"] for item in value}
                    found = set(db.scalars(select(Person.id).where(Person.id.in_(ids))).all()) if ids else set()
                    if found != ids:
                        raise CorrectionConflict("Proposed people no longer exist")
                    # No changes were appleied at submission time. Replace credits atomically on approval.
                    movie.people_roles = [MoviePerson(person_id=item["person_id"], role=item["role"]) for item in value]
                else:
                    setattr(movie, field, value)
            correction.status = "approved"
            correction.rejection_reason = None
            apply_trust_event(db, correction.user_id, TrustEvent.CORRECTION_APPROVED, str(correction.id))
        else:
            if not isinstance(reason, str) or not 10 <= len(reason.strip()) <= 1000:
                raise CorrectionError("Reason must contain 10-1000 characters")
            correction.status = "rejected"
            correction.rejection_reason = reason.strip()
        correction.reviewer_id = reviewer_id
        correction.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        result = db.scalar(select(MovieCorrection).where(MovieCorrection.id == correction_id)
                           .options(selectinload(MovieCorrection.author), selectinload(MovieCorrection.movie)))
        if result is None:
            raise CorrectionError("Correction could not be loaded")
        return result
    except Exception:
        db.rollback()
        raise
