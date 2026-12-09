import pytest
from sqlalchemy.exc import IntegrityError
from app.models.watchlist import Watchlist
from app.services import watchlist_service

def test_add_and_list_user_watchlist(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    entry = watchlist_service.add_to_watchlist(db, user.id, movie.id)
    assert entry.movie_id == movie.id
    found_entry = watchlist_service.get_watchlist_entry(db, user.id, movie.id)
    assert found_entry is not None
    assert found_entry.id == entry.id
    entries = watchlist_service.get_user_watchlist(db, user.id)
    assert len(entries) == 1
    assert entries[0].movie.title == movie.title
    
    
def test_users_watchlists_are_isolated(db, user_factory, movie_factory):
    alice, bob = user_factory(), user_factory()
    movie = movie_factory(status="approved")
    watchlist_service.add_to_watchlist(db, alice.id, movie.id)
    assert len(watchlist_service.get_user_watchlist(db, alice.id)) == 1
    assert watchlist_service.get_user_watchlist(db, bob.id) == []
    assert watchlist_service.get_watchlist_entry(db, bob.id, movie.id) is None
    
    
def test_delete_watchlist_entry(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    entry = watchlist_service.add_to_watchlist(db, user.id, movie.id)
    watchlist_service.remove_from_watchlist(db, entry)
    assert watchlist_service.get_watchlist_entry(db, user.id, movie.id) is None
    
    
def test_unique_watchlist_constraint(db, user_factory, movie_factory):
    user = user_factory()
    movie = movie_factory(status="approved")
    watchlist_service.add_to_watchlist(db, user.id, movie.id)
    db.add(Watchlist(user_id=user.id, movie_id=movie.id))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    
    
def test_different_users_can_save_same_movie(db, user_factory, movie_factory):
    alice, bob = user_factory(), user_factory()
    movie = movie_factory(status="approved")
    watchlist_service.add_to_watchlist(db, alice.id, movie.id)
    watchlist_service.add_to_watchlist(db, bob.id, movie.id)
    assert db.query(Watchlist).filter_by(movie_id=movie.id).count() == 2
    