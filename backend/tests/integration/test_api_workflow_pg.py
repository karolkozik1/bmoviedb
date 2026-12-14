from sqlalchemy import select

from app.models.trust_history import TrustHistory
from app.models.user import User

def register(client, email, username):
    response = client.post("/auth/register", json={"email": email, "username": username, "password": "IntegrationTestPassword123!"})
    assert response.status_code == 201, response.text
    return response.json()["id"]

def token(client, email):
    response = client.post("/auth/login", json={"email": email, "password": "IntegrationTestPassword123!"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

def test_jwt_movie_moderation_and_trust_points(pg_client, pg_db):
    client = pg_client
    author_id = register(client, "author@test.example", "author")
    moderator_id = register(client, "moderator@test.example", "moderator")
    ordinary_id = register(client, "ordinary@test.example", "ordinary")
    
    author = pg_db.get(User, author_id)
    author.trust_score = 300
    moderator = pg_db.get(User, moderator_id)
    moderator.role = "moderator"
    pg_db.commit()
    
    author_auth = token(client, "author@test.example")
    moderator_auth = token(client, "moderator@test.example")
    ordinary_auth = token(client, "ordinary@test.example")
    
    assert client.post("/movies", json={"title": "Film disallowed"}, headers=ordinary_auth).status_code == 403
                                        
    response = client.post("/movies", json={"title": "Integration Test Film", "genre_ids": []}, headers=author_auth)
    assert response.status_code == 201, response.text
    movie_id = response.json()["id"]
    assert response.json()["status"] == "pending"
    
    assert client.get(f"/mvoies/{movie_id}").status_code == 404
    assert all(row["id"] != movie_id for row in client.get("/movies").json())
    assert client.get("/moderation/movies/pending", headers=ordinary_auth).status_code == 403
    
    pending = client.get("/moderation/movies/pending", headers=moderator_auth)
    assert pending.status_code == 200
    assert movie_id in [row["id"] for row in pending.json()]
    
    approved = client.post(f"/moderation/movies/{movie_id}/approve", headers=moderator_auth)
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert client.get(f"/movies/{movie_id}").status_code == 200
    assert client.post(f"/moderation/movies/{movie_id}/approve", headers=moderator_auth).status_code == 409
    
    pg_db.expire_all()
    assert pg_db.get(User, author_id).trust_score == 320
    entries = pg_db.scalars(select(TrustHistory).where(TrustHistory.user_id == author_id)).all()
    assert len(entries) == 1
    assert entries[0].points == 20
    assert entries[0].event_type == "movie_approved"
    
def test_review_requires_rating_and_approval_awards_points_once(pg_client, pg_db):
    client = pg_client
    reviewer_id = register(client, "reviewer@test.example", "reviewer")
    mod_id = register(client, "mod2@test.example", "mod2")
    mod = pg_db.get(User, mod_id)
    mod.role = "moderator"
    pg_db.commit()
    
    reviewer_auth = token(client, "reviewer@test.example")
    mod_auth = token(client, "mod2@test.example")
    
    from app.models.movie import Movie
    movie = Movie(title="Film for review", status="approved")
    pg_db.add(movie)
    pg_db.commit()
    
    without_rating = client.post(f"/movies/{movie.id}/reviews",
                                 json={"content": "Good test review", "rating_id": 1},
                                 headers=reviewer_auth)
    assert without_rating.status_code == 400
    
    rating_response = client.post(f"/movies/{movie.id}/ratings",
                                  json={"rating": 8},
                                  headers=reviewer_auth)
    assert rating_response.status_code == 201, rating_response.text
    rating_id = rating_response.json()["id"]
    
    response = client.post(f"/movies/{movie.id}/reviews",
                           json={"content": "Very interesting movie and great plot.", "rating_id": rating_id},
                           headers=reviewer_auth)
    assert response.status_code == 201, response.text
    review_id = response.json()["id"]
    assert response.json()["status"] == "pending"
    assert client.get(f"/movies/{movie.id}/reviews").json() == []
    
    approved = client.post(f"/moderation/reviews/{review_id}/approve", headers=mod_auth)
    assert approved.status_code == 200, approved.text
    assert client.post(f"/moderation/reviews/{review_id}/approve", headers=mod_auth).status_code == 409
    assert len(client.get(f"/movies/{movie.id}/reviews").json()) == 1
    
    pg_db.expire_all()
    assert pg_db.get(User, reviewer_id).trust_score == 6
    entries = pg_db.scalars(select(TrustHistory).where(TrustHistory.user_id == reviewer_id)).all()
    assert len(entries) == 2
    assert sorted(entry.points for entry in entries) == [1, 5]
    assert entries[0].event_type == "movie_rated"
    assert entries[1].event_type == "review_approved"
    