import pytest
from sqlalchemy import select

from app.models.genre import Genre
from app.models.movie_correction import MovieCorrection
from app.models.trust_history import TrustHistory
from app.services.movie_correction_service import CorrectionConflict, CorrectionError, decide, propose


def test_proposal_keeps_published_movie_unchanged(db, user_factory, movie_factory):
    author = user_factory(score=300)
    film = movie_factory(status="approved")
    original_title = film.title
    correction = propose(db, film.id, author.id, {"title": "Better title"})
    assert correction.status == "pending"
    db.refresh(film)
    assert film.title == original_title
    assert correction.original_values == {"title": original_title}


def test_approval_updates_movie_and_awards_trust_once(db, user_factory, movie_factory):
    author = user_factory(score=300)
    mod = user_factory(role="moderator")
    film = movie_factory(status="approved")
    correction = propose(db, film.id, author.id, {"title": "New title"})
    approved = decide(db, correction.id, mod.id, approve=True)
    db.refresh(film)
    db.refresh(author)
    assert film.title == "New title"
    assert approved.status == "approved"
    assert author.trust_score == 310
    assert len(db.scalars(select(TrustHistory).where(TrustHistory.user_id == author.id)).all()) == 1
    with pytest.raises(CorrectionConflict):
        decide(db, correction.id, mod.id, approve=True)


def test_approval_trust_failure_rolls_back_changes(db, user_factory, movie_factory, monkeypatch):
    author = user_factory(score=300)
    mod = user_factory(role="moderator")
    film = movie_factory(status="approved")
    correction = propose(db, film.id, author.id, {"title": "New title"})

    def fail_trust_event(_db, _user_id, _event_type, _source_id):
        raise RuntimeError("trust service unavailable")

    monkeypatch.setattr("app.services.movie_correction_service.apply_trust_event", fail_trust_event)

    with pytest.raises(RuntimeError, match="trust service unavailable"):
        decide(db, correction.id, mod.id, approve=True)

    db.refresh(film)
    db.refresh(author)
    assert film.title != "New title"
    assert author.trust_score == 300
    assert db.get(MovieCorrection, correction.id).status == "pending"


def test_rejection_keeps_movie_and_reason(db, user_factory, movie_factory):
    author = user_factory(score=300)
    mod = user_factory(role="moderator")
    film = movie_factory(status="approved")
    before = film.title
    correction = propose(db, film.id, author.id, {"title": "Wrong new title"})
    declined = decide(db, correction.id, mod.id, approve=False, reason="Incorrect information")
    db.refresh(film)
    assert film.title == before
    assert declined.status == "rejected"
    assert declined.rejection_reason == "Incorrect information"


def test_stale_proposal_rejected_without_overwrite(db, user_factory, movie_factory):
    author = user_factory(score=300)
    mod = user_factory(role="moderator")
    film = movie_factory(status="approved")
    correction = propose(db, film.id, author.id, {"title": "Suggested title"})
    film.title = "Staff updated title"
    db.commit()
    with pytest.raises(CorrectionConflict):
        decide(db, correction.id, mod.id, approve=True)
    db.refresh(film)
    assert film.title == "Staff updated title"
    assert db.get(MovieCorrection, correction.id).status == "pending"


def test_correction_genres_and_validation(db, user_factory, movie_factory):
    author = user_factory(score=300)
    mod = user_factory(role="moderator")
    film = movie_factory(status="approved")
    genre = Genre(name="Test genre")
    db.add(genre)
    db.commit()
    with pytest.raises(CorrectionError):
        propose(db, film.id, author.id, {"genre_ids": [99999]})
    correction = propose(db, film.id, author.id, {"genre_ids": [genre.id]})
    decide(db, correction.id, mod.id, approve=True)
    db.refresh(film)
    assert {g.id for g in film.genres} == {genre.id}


def test_self_moderation_and_duplicate_submission_blocked(db, user_factory, movie_factory):
    author = user_factory(score=300)
    film = movie_factory(status="approved")
    correction = propose(db, film.id, author.id, {"description": "Changed"})
    with pytest.raises(CorrectionConflict):
        propose(db, film.id, author.id, {"title": "Again"})
    with pytest.raises(CorrectionConflict, match="You cannot moderate your own correction"):
        decide(db, correction.id, author.id, approve=True)


def test_self_moderation_message_precedes_processed_conflict(db, user_factory, movie_factory):
    author = user_factory(score=300)
    moderator = user_factory(role="moderator")
    film = movie_factory(status="approved")
    correction = propose(db, film.id, author.id, {"description": "Changed"})
    decide(db, correction.id, moderator.id, approve=True)

    with pytest.raises(CorrectionConflict, match="You cannot moderate your own correction"):
        decide(db, correction.id, author.id, approve=True)
