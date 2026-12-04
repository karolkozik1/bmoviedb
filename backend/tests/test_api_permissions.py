import pytest
import httpx

pytest.importorskip("pwdlib")

from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app

@pytest.fixture
async def client(db):
    def test_db():
        yield db
    
    app.dependency_overrides[get_db] = test_db
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        
def auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}

@pytest.mark.anyio
async def test_admin_users_access_control(client, user_factory):
    ordinary = user_factory(role="user")
    moderator = user_factory(role="moderator")
    admin = user_factory(role="admin")
    
    assert (await client.get("/admin/users")).status_code in (401, 403)
    assert (await client.get("/admin/users", headers=auth(ordinary))).status_code == 403
    assert (await client.get("/admin/users", headers=auth(moderator))).status_code == 403
    response = await client.get("/admin/users", headers=auth(admin))
    assert response.status_code == 200
    assert len(response.json()) == 3
    
@pytest.mark.anyio
async def test_moderator_queue_permissions(client, user_factory, movie_factory):
    ordinary = user_factory(role="user")
    moderator = user_factory(role="moderator")
    
    assert (await client.get("/moderation/movies/pending", headers=auth(ordinary))).status_code == 403
    response = await client.get("/moderation/movies/pending", headers=auth(moderator))
    assert response.status_code == 200
    assert response.json() == []

@pytest.mark.anyio
async def test_moderator_movie_approval_conflict(client, user_factory, movie_factory):
    moderator = user_factory(role="moderator")
    movie = movie_factory(status="approved")
    
    response = await client.post(f"/moderation/movies/{movie.id}/approve", headers=auth(moderator))
    assert response.status_code == 409
    
@pytest.mark.anyio
async def test_rejected_review_does_not_award_approval_points(client, db, user_factory, movie_factory, review_factory):
    from app.models.rating import Rating
    from app.models.review import Review
    from app.models.user import User
    
    author = user_factory()
    moderator = user_factory(role="moderator")
    movie = movie_factory(status="approved")
    rating = Rating(user_id=author.id, movie_id=movie.id, rating=8)
    db.add(rating)
    db.flush()
    review = Review(user_id=author.id, 
                    movie_id=movie.id, 
                    rating_id=rating.id, 
                    content="Great movie to review!", 
                    status="pending"
                    )
    db.add(review)
    db.flush()
    
    response = await client.post(
        f"/moderation/reviews/{review.id}/reject",
        headers=auth(moderator),
        json={"reason": "Inappropriate content"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    db.expire_all()
    assert db.get(User, author.id).trust_score == 0
    