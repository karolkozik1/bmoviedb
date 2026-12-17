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
    
