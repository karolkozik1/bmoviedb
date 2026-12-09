import pytest
import httpx

from app.main import app
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.services import user_service

@pytest.fixture
def isolated_limiter():
    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        yield limiter
    finally:
        limiter.reset()
        limiter.enabled = previous_enabled
        
@pytest.fixture
def no_database():
    def fake_db():
        yield object()
    app.dependency_overrides[get_db] = fake_db
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)
        
@pytest.mark.anyio
async def test_login_returns_429_after_five_attempts(isolated_limiter, no_database, monkeypatch):
    monkeypatch.setattr(user_service, "authenticate_user", lambda *a, **k: None)
    transport = httpx.ASGITransport(app=app, client=("198.51.100.21", 50001))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for attempt in range(5):
            response = await client.post("/auth/login", json={"email": "nobody@example.org", "password": "WrongPassword123!"})
            assert response.status_code == 401, (attempt, response.text)
        response = await client.post("/auth/login", json={"email": "nobody@example.org", "password": "WrongPassword123!"})
        assert response.status_code == 429, response.text
        
@pytest.mark.anyio
async def test_rate_limit_is_per_ip(isolated_limiter, no_database, monkeypatch):
    monkeypatch.setattr(user_service, "authenticate_user", lambda *a, **k: None)
    payload = {"email": "nobody@example.org", "password": "WrongPassword123!"}
    first = httpx.ASGITransport(app=app, client=("198.51.100.22", 50002))
    second = httpx.ASGITransport(app=app, client=("198.51.100.23", 50003))
    async with httpx.AsyncClient(transport=first, base_url="http://testserver") as a:
        for _ in range(5):
            assert (await a.post("/auth/login", json=payload)).status_code == 401
        assert (await a.post("/auth/login", json=payload)).status_code == 429
    async with httpx.AsyncClient(transport=second, base_url="http://testserver") as b:
        assert (await b.post("/auth/login", json=payload)).status_code == 401
        
@pytest.mark.anyio
async def test_register_returns_429_after_three_attempts(isolated_limiter, no_database, monkeypatch):
    monkeypatch.setattr(user_service, "get_user_by_email", lambda *a, **k: object())
    payload = {"email": "existing@example.org", "username": "existinguser", "password": "ExamplePassword123!"}
    transport = httpx.ASGITransport(app=app, client=("198.51.100.24", 50004))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for _ in range(3):
            response = await client.post("/auth/register", json=payload)
            assert response.status_code == 409, response.text
        response = await client.post("/auth/register", json=payload)
        assert response.status_code == 429, response.text
        

@pytest.mark.anyio
async def test_admin_without_token_is_denied(no_database, isolated_limiter):
    transport = httpx.ASGITransport(app=app, client=("198.51.100.25", 50005))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/admin/users")
        assert response.status_code in (401, 403), response.text
        
@pytest.mark.anyio
async def test_register_bad_input_returns_422(no_database, isolated_limiter):
    transport = httpx.ASGITransport(app=app, client=("198.51.100.26", 50006))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/auth/register", json={"email": "not-an-email", "username": "x", "password": "short"})
        assert response.status_code == 422, response.text
        

@pytest.mark.anyio
async def test_cors_preflight_allowed_origin(no_database, isolated_limiter):
    transport = httpx.ASGITransport(app=app, client=("198.51.100.27", 50007))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.options("/auth/login", headers={"Origin": "http://localhost:3000",
                                            "Access-Control-Request-Method": "POST",
                                            "Access-Control-Request-Headers": "content-type,authorization" }
                                        )
        assert response.status_code == 200, response.text
        assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
        
        
@pytest.mark.anyio
async def test_cors_preflight_disallowed_origin(no_database, isolated_limiter):
    transport = httpx.ASGITransport(app=app, client=("198.51.100.28", 50008))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.options("/auth/login", headers={"Origin": "https://untrusted.example",
                                            "Access-Control-Request-Method": "POST"}
                                        )
        assert response.headers.get("access-control-allow-origin") is None