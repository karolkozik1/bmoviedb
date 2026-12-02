import pytest
from sqlalchemy import select

from app.core.trust import TrustEvent
from app.models.trust_history import TrustHistory
from app.models.movie import Movie
from app.models.user import User
from app.services import moderation_service

def test_approve_movie_with_author_awards_points_once(db, user_factory, movie_factory):
    author = user_factory(score=300)
    moderator = user_factory(role="moderator")
    movie = movie_factory(creator=author)
    
    result = moderation_service.approve_movie(db=db, movie_id=movie.id, moderator_id=moderator.id)
    assert result.status == "approved"
    assert result.approved_by_user_id == moderator.id
    assert db.get(User, author.id).trust_score == 320 
    history = db.scalars(select(TrustHistory)).all()
    assert len(history) == 1
    assert history[0].event_type == TrustEvent.MOVIE_APPROVED.value
    
    with pytest.raises(moderation_service.InvalidMovieStatusError):
        moderation_service.approve_movie(db=db, movie_id=movie.id, moderator_id=moderator.id)
    assert db.get(User, author.id).trust_score == 320
    
def test_approve_of_legacy_movie_is_commited(db, user_factory, movie_factory):
    moderator = user_factory(role="moderator")
    movie = movie_factory(status="approved", creator=None)
    moderation_service.approve_movie(db=db, movie_id=movie.id, moderator_id=moderator.id)
    db.expire_all()
    assert db.get(Movie, movie.id).status == "approved"
    
def test_rejection_of_legacy_movie_is_commited(db, user_factory, movie_factory):
    moderator = user_factory(role="moderator")
    movie = movie_factory(status="pending", creator=None)
    moderation_service.reject_movie(db=db, movie_id=movie.id, moderator_id=moderator.id, reason="Film duplicate")
    db.expire_all()
    assert db.get(Movie, movie.id).status == "rejected"
    
def test_reject_movie_decreses_score_and_saves_reason(db, user_factory, movie_factory):
    author = user_factory(score=300)
    moderator = user_factory(role="moderator")
    movie = movie_factory(creator=author)
    result = moderation_service.reject_movie(db=db, movie_id=movie.id, moderator_id=moderator.id, reason="Film already exists in the database")
    assert result.status == "rejected"
    assert result.rejection_reason == "Film already exists in the database"
    assert db.get(User, author.id).trust_score == 290
    
def test_failed_trust_award_rolls_back_movie_status(db, user_factory, movie_factory, monkeypatch):
    author = user_factory(score=300)
    moderator = user_factory(role="moderator")
    movie = movie_factory(creator=author)
    
    def crash(*args, **kwargs):
        raise RuntimeError("Simulated failure")
    
    monkeypatch.setattr(moderation_service, "apply_trust_event", crash)
    with pytest.raises(ValueError, match="Simulated trust error"):
        moderation_service.approve_movie(db=db, movie_id=movie.id, moderator_id=moderator.id)
    
    db.expire_all()
    assert db.get(Movie, movie.id).status == "pending"
    assert db.get(User, author.id).trust_score == 300