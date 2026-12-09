import pytest
from sqlalchemy.exc import IntegrityError

from app.models.rating import Rating
from app.models.trust_history import TrustHistory
from app.services import rating_service

def test_first_rating_creates_entry_and_awards_trust(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    result = rating_service.create_or_update_rating(db, user.id, movie.id, 8)
    assert result.rating == 8
    assert db.query(Rating).filter_by(user_id=user.id, movie_id=movie.id).count() == 1
    db.refresh(user)
    assert user.trust_score == 1
    assert db.query(TrustHistory).filter_by(user_id=user.id, event_type="movie_rated").count() == 1
    
    
def test_changing_rating_preserves_id_and_does_not_award_again(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    first = rating_service.create_or_update_rating(db, user.id, movie.id, 4)
    second = rating_service.create_or_update_rating(db, user.id, movie.id, 9)
    assert second.id == first.id
    assert second.rating == 9
    assert db.query(Rating).filter_by(user_id=user.id, movie_id=movie.id).count() == 1
    db.refresh(user)
    assert user.trust_score == 1
    
    
def test_rating_average_and_count(db, user_factory, movie_factory):
    movie = movie_factory(status="approved")
    users = [user_factory() for _ in range(3)]
    for user, value in zip(users, (6, 8, 10)):
        rating_service.create_or_update_rating(db, user.id, movie.id, value)
    avg, count = rating_service.get_movie_rating_average(db, movie.id)
    assert avg == pytest.approx(8.0)
    assert count == 3
    
    
def test_movie_without_ratings_has_null_average(db, movie_factory):
    movie = movie_factory(status="approved")
    assert rating_service.get_movie_rating_average(db, movie.id) == (None, 0)
    
    
def test_delete_rating_leaves_no_rating(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    rating_service.create_or_update_rating(db, user.id, movie.id, 7)
    rating_service.delete_user_rating(db, user.id, movie.id)
    assert rating_service.get_user_rating(db, user.id, movie.id) is None
    
    
def test_database_prevents_duplicate_rating(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    db.add_all([Rating(user_id=user.id, movie_id=movie.id, rating=4),
                Rating(user_id=user.id, movie_id=movie.id, rating=5)
                ])
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
