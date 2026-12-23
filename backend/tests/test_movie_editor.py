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
    film = movie_factory(status="pending")
    original_title = film.title
    with pytest.raises(ValueError, match="Unknown genre"):
        update_movie(db, film, MovieUpdate(title="Should not save", genre_ids=[999999]))
    db.refresh(film)
    assert film.title == original_title
    
def test_update_rejects_moderation_and_rating_fields():
    with pytest.raises(ValidationError):
        MovieUpdate.model_validate({"title": "Tamper", "status": "approved"})
    with pytest.raises(ValidationError):
        MovieUpdate.model_validate({"rating": 10})
        
def test_credits_added_once_and_removed(db, movie_factory):
    film = movie_factory(status="pending")
    person = Person(first_name="John", last_name="Smith")
    db.add(person)
    db.commit()
    movie_person_relation = add_person_to_movie(db, film, person.id, " DIRECTOR ")
    assert movie_person_relation.role == "director"
    with pytest.raises(ValueError, match="already has"):
        add_person_to_movie(db, film, person.id, "director")
    assert len(db.scalars(select(MoviePerson).where(MoviePerson.movie_id == film.id)).all()) == 1
    assert remove_person_from_movie(db, film, person.id, "director") is True
    assert remove_person_from_movie(db, film, person.id, "director") is False
    