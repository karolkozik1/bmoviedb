import pytest
from sqlalchemy.exc import IntegrityError
from app.models.rating import Rating
from app.models.review import Review
from app.services import review_service

def _rating(db, user, movie):
    r = Rating(user_id=user.id, movie_id=movie.id, rating=8)
    db.add(r)
    db.commit()
    return r


def test_create_review_is_pending(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    rating = _rating(db, user, movie)
    review = review_service.create_review(db, user.id, movie.id, rating.id, "Very good movie!")
    assert review.status == "pending"
    assert review.rating_id == rating.id
    found_review = review_service.get_review_by_user_and_movie(db, user.id, movie.id)
    assert found_review is not None
    assert found_review.id == review.id
    assert review_service.get_review_for_movie(db, movie.id) == []
    
    
def test_only_approved_reviews_are_public(db, user_factory, movie_factory):
    movie = movie_factory(status="approved")
    author_a, author_b = user_factory(), user_factory()
    a = review_service.create_review(db, author_a.id, movie.id, _rating(db, author_a, movie).id, "First review text")
    b = review_service.create_review(db, author_b.id, movie.id, _rating(db, author_b, movie).id, "Second review text")
    a.status = "approved"
    b.status = "rejected"
    db.commit()
    visible = review_service.get_review_for_movie(db, movie.id)
    assert [review.id for review in visible] == [a.id]
    
    
def test_edit_approved_review_returns_to_pending(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    rating = _rating(db, user, movie)
    review = review_service.create_review(db, user.id, movie.id, rating.id, "Original review")
    review.status = "approved"
    review.rejection_reason = "previous reason"
    db.commit()
    updated = review_service.update_review(db, review, "Updated review content")
    assert updated.status == "pending"
    assert updated.rejection_reason is None
    assert review_service.get_review_for_movie(db, movie.id) == []
    
    
def test_delete_own_review_service(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    rating = _rating(db, user, movie)
    review = review_service.create_review(db, user.id, movie.id, rating.id, "Good review content")
    review_service.delete_review(db, review)
    assert review_service.get_review_by_user_and_movie(db, user.id, movie.id) is None
    
    
def test_database_prevents_second_review_for_same_movie(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    rating = _rating(db, user, movie)
    review_service.create_review(db, user.id, movie.id, rating.id, "First review text")
    db.add(Review(user_id=user.id, movie_id=movie.id, rating_id=rating.id, content="Second review text", status="pending"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    
    
def test_review_listing_is_paginated(db, user_factory, movie_factory):
    movie = movie_factory(status="approved")
    ids = []
    for i in range(4):
        user = user_factory()
        rating = _rating(db, user, movie)
        review = review_service.create_review(db, user.id, movie.id, rating.id, f"Review number {i}")
        review.status = "approved"
        db.commit()
        ids.append(review.id)
    first_page = review_service.get_review_for_movie(db, movie.id, skip=0, limit=2)
    second_page = review_service.get_review_for_movie(db, movie.id, skip=2, limit=2)
    assert len(first_page) == len(second_page) == 2
    assert {r.id for r in first_page}.isdisjoint({r.id for r in second_page})
    assert {r.id for r in first_page + second_page} == set(ids)
    