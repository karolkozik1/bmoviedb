import pytest
from sqlalchemy import func, select

from app.core.trust import TrustEvent, get_trust_level
from app.models.trust_history import TrustHistory
from app.models.user import User
from app.services.trust_service import apply_trust_event, get_trust_history, get_user_trust_summary

def test_approve_review_adds_five_points_and_history(db, user_factory):
    user = user_factory()
    event = apply_trust_event(db, user.id, event_type=TrustEvent.REVIEW_APPROVED, source_id="review-100")
    db.commit()
    
    assert event is not None
    assert event.points == 5
    assert event.score_after == 5   
    assert db.get(User, user.id).trust_score == 5
    assert [(e.event_type, e.source_id) for e in get_trust_history(db, user.id)] == [("review_approved", "review-100")]
    
def test_identical_event_is_idempotent(db, user_factory):
    user = user_factory()
    first = apply_trust_event(db, user.id, TrustEvent.MOVIE_APPROVED, "movie-12")
    db.commit()
    second = apply_trust_event(db, user.id, TrustEvent.MOVIE_APPROVED, "movie-12")
    db.commit()
    
    assert first is not None
    assert second is None
    assert db.get(User, user.id).trust_score == 20
    assert db.scalar(select(func.count()).select_from(TrustHistory)) == 1
    
def test_different_sources_are_counted_separately(db, user_factory):
    user = user_factory()
    apply_trust_event(db, user.id, TrustEvent.REVIEW_APPROVED, "review-1")
    apply_trust_event(db, user.id, TrustEvent.REVIEW_APPROVED, "review-2")
    db.commit()
    
    assert db.get(User, user.id).trust_score == 10
    assert len(get_trust_history(db, user.id)) == 2
    
def test_negative_points_cannot_make_balance_negative(db, user_factory):
    user = user_factory(score=5)
    event =apply_trust_event(db, user.id, TrustEvent.RULE_VIOLATION, "warning-1")
    db.commit()
    assert event.points == -5
    assert event.score_after == 0
    assert db.get(User, user.id).trust_score == 0
    
def test_normal_negative_points(db, user_factory):
    user = user_factory(score=100)
    event = apply_trust_event(db, user.id, TrustEvent.MOVIE_REJECTED, "movie-9")
    db.commit()
    assert event.points == -10
    assert db.get(User, user.id).trust_score == 90
    
def test_missing_user_is_rejected(db):
    with pytest.raises(ValueError, match="User not found"):
        apply_trust_event(db, user_id=9999, event_type=TrustEvent.MOVIE_APPROVED, source_id="movie-1")
        
@pytest.mark.parametrize("score,expected", [(0, "new"), (99, "new"), 
                                            (100, "active"), (299, "active"), 
                                            (300, "trusted"), (699, "trusted"), 
                                            (700, "high_trust")])

def test_trust_levels(score, expected):
    assert get_trust_level(score) == expected
    
def test_trust_summary_reflects_role_and_score(user_factory):
    basic = user_factory(role="user", score=299)
    moderator = user_factory(role="moderator", score=0)
    assert get_user_trust_summary(basic)["can_submit_movies"] is False
    assert get_user_trust_summary(moderator)["can_submit_movies"] is True
    
def test_rollback_reverts_score_and_history(db, user_factory):
    user = user_factory()
    apply_trust_event(db, user.id, TrustEvent.REVIEW_APPROVED, "review-rollback")
    db.rollback()
    db.expire_all()
    
    assert db.get(User, user.id).trust_score == 0
    assert get_trust_history(db, user.id) == []