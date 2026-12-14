"""Testy INTEGRACYJNE — wymagają lokalnego, osobnego PostgreSQL na porcie 5433.

UWAGA: Base.metadata.drop_all(...) usuwa tabele w bmoviedb_test PRZED KAŻDYM
TESTEM. Nigdy nie używaj tu bazy developerskiej ani produkcyjnej.
"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    try:
        test_url = make_url(TEST_DATABASE_URL)
        if (
            test_url.drivername == "postgresql+psycopg"
            and test_url.database == "bmoviedb_test"
            and test_url.host in {"localhost", "127.0.0.1"}
            and test_url.port == 5433
            and test_url.username == "bmoviedb_test_user"
        ):
            os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    except Exception:
        pass

from app.db.base import Base
from app.db.session import get_db
from app.main import app
import app.models as _app_models


@pytest.fixture(scope="session")
def pg_engine():
    url_string = os.environ.get("TEST_DATABASE_URL")
    if not url_string:
        pytest.skip("TEST_DATABASE_URL not set, skipping integration PostgreSQL tests")

    try:
        url = make_url(url_string)
    except Exception as error:
        pytest.fail(f"Invalid TEST_DATABASE_URL: {error}")

    if not (
        url.drivername == "postgresql+psycopg"
        and url.database == "bmoviedb_test"
        and url.host in {"localhost", "127.0.0.1"}
        and url.port == 5433
        and url.username == "bmoviedb_test_user"
    ):
        pytest.fail(
            "Unsafe TEST_DATABASE_URL, must be a local bmoviedb_test database "
            "on port 5433"
        )

    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as error:
        engine.dispose()
        pytest.fail(f"Could not connect to the integration PostgreSQL database: {error}")

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def pg_db(pg_engine):
    Base.metadata.drop_all(bind=pg_engine)
    Base.metadata.create_all(bind=pg_engine)

    with Session(pg_engine, expire_on_commit=False) as session:
        try:
            yield session
        finally:
            session.rollback()

    Base.metadata.drop_all(bind=pg_engine)


@pytest.fixture
def pg_client(pg_db):
    def override_db():
        yield pg_db

    limiter = app.state.limiter
    original_enabled = limiter.enabled
    try:
        limiter.enabled = False
        app.dependency_overrides[get_db] = override_db
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        limiter.enabled = original_enabled
