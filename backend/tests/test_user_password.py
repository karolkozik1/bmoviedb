import httpx
import pytest

from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.main import app
from app.models.user import User

OLD = "OldPassword123!"
NEW = "NewStrongPassword456!"

@pytest.fixture
def account(db):
    user = User(username="alice_pwd",
                email="alice_pwd@example.com",
                password_hash=hash_password(OLD),
                role="user",
                trust_score=0,
                is_active=True)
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
        transport = httpx.ASGITransport(app=app, client=("198.51.100.92", 50192))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)
        limiter.reset()
        limiter.enabled = previous_enabled
        
        
def headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def payload(*, old=OLD, new=NEW):
    return {"current_password": old, "new_password": new}


@pytest.mark.anyio
async def test_password_change_succeeds(client, db, account):
    response = await client.patch("/users/me/password", headers=headers(account), json=payload())
    assert response.status_code == 204, response.text
    assert not response.content
    db.refresh(account)
    assert verify_password(NEW, account.password_hash)
    assert not verify_password(OLD, account.password_hash)
    
    
@pytest.mark.anyio
async def test_wrong_current_password_does_not_change_password(client, db, account):
    response = await client.patch("/users/me/password", headers=headers(account), json=payload(old="WrongPassword789!"))
    assert response.status_code == 401, response.text
    db.refresh(account)
    assert verify_password(OLD, account.password_hash)
    
    
@pytest.mark.anyio
async def test_same_password_is_rejected(client, db, account):
    response = await client.patch("/users/me/password", headers=headers(account), json=payload(new=OLD))
    assert response.status_code == 409, response.text
    db.refresh(account)
    assert verify_password(OLD, account.password_hash)
    
    
@pytest.mark.anyio
async def test_password_change_requires_jwt(client, account):
    response = await client.patch("/users/me/password", json=payload())
    assert response.status_code in (401, 403), response.text
    
    
@pytest.mark.anyio
async def test_password_too_short_is_rejected(client, db, account):
    response = await client.patch("/users/me/password", headers=headers(account), json=payload(new="short"))
    assert response.status_code == 422, response.text
    db.refresh(account)
    assert verify_password(OLD, account.password_hash)
    
    
@pytest.mark.anyio
async def test_missing_current_password_is_rejected(client, db, account):
    response = await client.patch("/users/me/password", headers=headers(account), json={"new_password": NEW})
    assert response.status_code == 422, response.text
    db.refresh(account)
    assert verify_password(OLD, account.password_hash)
    
    
@pytest.mark.anyio
async def test_login_works_with_new_password_only(client, db, account):
    change = await client.patch("/users/me/password", headers=headers(account), json=payload())
    assert change.status_code == 204, change.text
    new_login = await client.post("/auth/login", json={"email": account.email, "password": NEW})
    assert new_login.status_code == 200, new_login.text
    assert new_login.json()["access_token"]
    old_login = await client.post("/auth/login", json={"email": account.email, "password": OLD})
    assert old_login.status_code == 401, old_login.text
    
    
@pytest.mark.anyio
async def test_password_change_rate_limited(client, account):
    for attempt in range(5):
        response = await client.patch("/users/me/password", headers=headers(account), json=payload(old="WrongPassword789!"))
        assert response.status_code == 401, (attempt, response.text)
    response = await client.patch("/users/me/password", headers=headers(account), json=payload(old="WrongPassword789!"))
    assert response.status_code == 429, response.text
    
    
@pytest.mark.anyio
async def test_general_profile_patch_cannot_change_passwor(client, db, account):
    response = await client.patch("/users/me", headers=headers(account), json={"password": NEW})
    assert response.status_code == 422, response.text
    db.refresh(account)
    assert verify_password(OLD, account.password_hash)
    assert not verify_password(NEW, account.password_hash)