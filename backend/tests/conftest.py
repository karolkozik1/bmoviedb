"""Izolowana baza SQLite do szybkich testów logiki biznesowej.

Nie używa bazy PostgreSQL aplikacji. Osobne testy integracyjne powinny
sprawdzić blokady SELECT FOR UPDATE i migracje na PostgreSQL.
"""
import os

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-do-not-use-in-production"

from app.db.base import Base
import app.models  # noqa: F401, E402
from app.models.user import User
from app.models.movie import Movie
from app.models.rating import Rating
from app.models.review import Review

@pytest.fixture
def db():
    engine = create_engine(os.environ["DATABASE_URL"],connect_args={"check_same_thread": False},poolclass=StaticPool)
    
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
        
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
        session.rollback()
    engine.dispose()
    
@pytest.fixture
def user_factory(db):
    def create(*, score=0, role="user", active=True):
        n = len(db.query(User).all()) + 1
        user = User(
            username=f"testuser{n}",
            email=f"testuser{n}@example.com",
            password_hash="unused-in-service-tests",
            role=role,
            trust_score=score,
            is_active=active,
        )
        db.add(user)
        db.commit()
        return user
    return create

@pytest.fixture
def movie_factory(db):
    def create(*, creator=None, status="pending", rating=None, is_active=True):
        n = len(db.query(Movie).all()) + 1
        movie = Movie(
            title=f"Test Movie {n}",
            original_title=f"Test Movie {n}",
            description=f"Description for Test Movie {n}",
            release_year=1969 + n,
            release_date=None,
            duration_minutes=90 + n,
            created_by_user_id=creator.id if creator else None,
            status=status,
            rating=rating,
            is_active=is_active
        )
        db.add(movie)
        db.commit()
        return movie
    return create

@pytest.fixture
def review_factory(db):
    def create(*, author, movie, status="pending", content="A test review", rating_value=8):
        rating = Rating(user_id=author.id, movie_id=movie.id, rating=rating_value)
        db.add(rating)
        db.flush()

        review = Review(
            user_id=author.id,
            movie_id=movie.id,
            rating_id=rating.id,
            content=content,
            status=status,
        )
        db.add(review)
        db.commit()
        return review
    return create