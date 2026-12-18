from app.schemas.movie import MovieRead
from app.schemas.review import ReviewRead, ReviewPublicRead
from app.models.user import User
from app.models.movie import Movie
from app.models.rating import Rating
from app.models.review import Review
from app.services.movie_service import get_movies_submitted_by_user


def test_review_schemas_include_author_username(db, user_factory, movie_factory):
    author = user_factory()
    movie = movie_factory(status="approved")
    rating = Rating(user_id=author.id, movie_id=movie.id, rating=8)
    db.add(rating)
    db.flush()
    review = Review(user_id=author.id, movie_id=movie.id, rating_id=rating.id, content="Excellent movie", status="approved")
    db.add(review)
    db.commit()
    assert ReviewRead.model_validate(review).author_username == author.username
    assert ReviewPublicRead.model_validate(review).author_username == author.username
    
def test_private_movie_response_includes_creator(db, user_factory, movie_factory):
    author = user_factory()
    movie = movie_factory(creator=author)
    assert MovieRead.model_validate(movie).created_by_username == author.username
    
def test_user_submissions_are_isolated_and_show_all_statuses(db, user_factory, movie_factory):
    a = user_factory()
    b = user_factory()
    for status in ("pending", "approved", "rejected"):
        movie_factory(creator=a, status=status)
    movie_factory(creator=b, status="pending")
    result = get_movies_submitted_by_user(db, a.id)
    assert len(result) == 3
    assert {movie.status for movie in result} == {"pending", "approved", "rejected"}
    assert all(movie.created_by_user_id == a.id for movie in result)
    