import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.models.genre import Genre
from app.models.person import Person
from app.models.movie_person import MoviePerson
from app.schemas.movie import MovieUpdate
from app.services.movie_service import add_person_to_movie, remove_person_from_movie, update_movie

def test_staff_update_fields_and_genres(db, movie_factory):
    film = movie_factory(status="approved")
    genre = Genre(name="Drama")
    db.add(genre)
    db.commit()
    update_movie(db, film, MovieUpdate(title="Edited movie", genre_ids=[genre.id, genre.id], duration_minutes=120))
    db.refresh(film)
    assert film.title == "Edited movie"
    assert film.duration_minutes == 120
    assert [entry.id for entry in film.genres] == [genre.id]
    assert film.status == "approved"
    
def test_unknown_genre_keeps_movie_unchanged(db, movie_factory):
    