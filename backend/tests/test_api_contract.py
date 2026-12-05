import pytest
pytest.importorskip("pwdlib")

from fastapi.testclient import TestClient
from app.core.security import create_access_token
from app.db.session import get_db
from app.main import app

@pytest.fixture
def client(db):
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        
def headers(user):
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}

def test_public_movie_does_not_expose_moderation_fields(client, movie_factory):
    movie = movie_factory(status="approved")
    result = client.get(f"/movies/{movie.id}")
    assert result.status_code == 200, result.text
    for secret in ("created_by_user_id", "approved_by_user_id", "approved_at", "rejection_reason", "status", "is_active"):
        assert secret not in result.json()

def test_movie_create_rejects_server_controlled_fields(client, user_factory):
    author = user_factory(score=300)
    response = client.post("/movies", json={"title": "Test Movie", "rating": 10.0, "is_active": False}, headers=headers(author))
    assert response.status_code == 422, response.text
    accepted = client.post("/movies", json={"title": "Test Movie"}, headers=headers(author))
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["rating"] is None
    assert accepted.json()["is_active"] is True
    
def test_dictionary_mutations_require_moderation_role(client, user_factory):
    ordinary = user_factory()
    assert client.post("/genres", json={"name":"Science Fiction"}, headers=headers(ordinary)).status_code == 403
    assert client.post("/people", json={"first_name": "Alan", "last_name": "Smithee"}, headers=headers(ordinary)).status_code == 403
    moderator = user_factory(role="moderator")
    response = client.post("/genres", json={"name": "Science Fiction"}, headers=headers(moderator))
    assert response.status_code == 201, response.text
    
def test_partial_movie_update_patch_is_available(client, user_factory, movie_factory):
    admin = user_factory(role="admin")
    movie = movie_factory(status="approved")
    response = client.patch(f"/movies/{movie.id}", json={"title": "Changed Title"}, headers=headers(admin))
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Changed Title"
