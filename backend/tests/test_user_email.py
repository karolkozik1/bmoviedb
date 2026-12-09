import httpx
import pytest

from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import app
from app.models.user import User


@pytest.fixture
def account(db):
    user = User(username="alice",
                email="alice@example.com",
                password_hash=hash_password("OldPassword123!"),
                role="user",
                trust_score=0,
                is_active=True
                )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@pytest.fixture
def other_account(db):
    user = User(username="bob",
                email="bob@example.com",
                password_hash=hash_password("OtherPassword123!"),
                role="user",
                trust_score=0,
                is_active=True
                )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@pytest.fixture
async def client(db):
    def test_db():
        yield db
    
    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    app.dependency_overrides[get_db] = test_db
    try:
        transport = httpx.ASGITransport(app=app, client=("198.51.100.91", 50191))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        limiter.reset()
        limiter.enabled = previous_enabled
        

def headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}

def change_payload(*, new_email="alice.new@example.com", password="OldPassword123!"):
    return {"new_email": new_email, "current_password": password}


@pytest.mark.anyio
async def test_email_change_succeeds(client, db, account):
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload())
    assert response.status_code == 200, response.text
    assert response.json()["email"] == "alice.new@example.com"
    assert "password_hash" not in response.json()
    db.refresh(account)
    assert account.email == "alice.new@example.com"
    
    
@pytest.mark.anyio
async def test_wrong_password_does_not_change_email(client, db, account):
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(password="WrongPassword123!"))
    assert response.status_code == 401, response.text
    db.refresh(account)
    assert account.email == "alice@example.com"
    
    
@pytest.mark.anyio
async def test_email_taken_by_another_user_is_rejected(client, db, account, other_account):
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(new_email="bob@example.com"))
    assert response.status_code == 409, response.text
    db.refresh(account)
    assert account.email == "alice@example.com"
    
    
@pytest.mark.anyio
async def test_same_email_is_rejected(client, account):
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(new_email="alice@example.com"))
    assert response.status_code == 409, response.text
    
    
@pytest.mark.anyio
async def test_email_change_requires_jwt(client, account):
    response = await client.patch("/users/me/email", json=change_payload())
    assert response.status_code in (401, 403), response.text
    
    
@pytest.mark.anyio
async def test_invalid_email_is_rejected(client, account):
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(new_email="invalid-address"))
    assert response.status_code == 422, response.text
    
    
@pytest.mark.anyio
async def test_general_profile_patch_cannot_change_email(client, db, account):
    response = await client.patch("/users/me", headers=headers(account), json={"email": "bypass@example.com"})
    assert response.status_code in (200, 422), response.text
    db.refresh(account)
    assert account.email == "alice@example.com"
    
    
@pytest.mark.anyio
async def test_login_works_only_with_new_email(client, db, account):
    change = await client.patch("/users/me/email", headers=headers(account), json=change_payload())
    assert change.status_code == 200, change.text
    new_login = await client.post("/auth/login", json={"email": "alice.new@example.com", "password": "OldPassword123!"})
    assert new_login.json()["access_token"]
    old_login = await client.post("/auth/login", json={"email": "alice@example.com", "password": "OldPassword123!"})
    assert old_login.status_code == 401, old_login.text
    
    
@pytest.mark.anyio
async def test_email_change_is_rate_limited(client, account):
    for attempt in range(5):
        response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(password="WrongPassword123!"))
        assert response.status_code == 401, (attempt, response.text)
    response = await client.patch("/users/me/email", headers=headers(account), json=change_payload(password="WrongPassword123!"))
    assert response.status_code == 429, response.text