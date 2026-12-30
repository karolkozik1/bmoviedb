import pytest
from sqlalchemy import select

from app.models.movie_person import MoviePerson
from app.models.person import Person
from app.models.trust_history import TrustHistory
from app.services.movie_correction_service import propose, decide, CorrectionError, CorrectionConflict
from app.services.admin_service import update_user_role
from app.core.roles import UserRole

def _person(db, first):
    p = Person(first_name=first, last_name='Tester')
    db.add(p)
    db.commit()
    return p

def test_credits_are_not_published_before_approval(db, user_factory, movie_factory):
    author, mod = user_factory(score=300), user_factory(role='moderator')
    movie = movie_factory(status='approved')
    john = _person(db, 'John')
    movie.people_roles = [MoviePerson(person_id=john.id, role='actor')]
    db.commit()
    jane = _person(db, 'Jane')
    correction = propose(db, movie.id, author.id, {'people_roles': [{'person_id': jane.id, 'role': 'director'}]})
    db.refresh(movie)
    assert {(c.person_id, c.role) for c in movie.people_roles} == {(john.id, 'actor')}
    assert correction.original_values['people_roles'] == [{'person_id': john.id, 'role': 'actor'}]
    decide(db, correction.id, mod.id, approve=True)
    db.expire_all()
    assert {(c.person_id, c.role) for c in db.get(type(movie), movie.id).people_roles} == {(jane.id, 'director')}
    assert db.get(type(author), author.id).trust_score == 310
    assert len(db.scalars(select(TrustHistory).where(TrustHistory.user_id == author.id)).all()) == 1
    with pytest.raises(CorrectionConflict):
        decide(db, correction.id, mod.id, approve=True)
        
def test_credits_rejection_keeps_original(db, user_factory, movie_factory):
    author, mod = user_factory(score=300), user_factory(role='moderator')
    movie = movie_factory(status='approved')
    p = _person(db,'Alice')
    corr = propose(db, movie.id, author.id, {'people_roles': [{'person_id': p.id, 'role': 'writer'}]})
    decide(db, corr.id, mod.id, approve=False, reason='Credits could not be verified')
    db.expire_all()
    assert db.get(type(movie), movie.id).people_roles == []
    
def test_credits_conflict_does_not_overwrite_staff_changes(db, user_factory, movie_factory):
    author, mod = user_factory(score=300), user_factory(role='moderator')
    movie = movie_factory(status='approved')
    a, b = _person(db, 'Anna'), _person(db, 'Bob')
    corr = propose(db, movie.id, author.id, {'people_roles': [{'person_id': a.id, 'role': 'actor'}]})
    movie.people_roles = [MoviePerson(person_id=b.id, role='producer')]
    db.commit()
    with pytest.raises(CorrectionConflict, match='changed since submission'):
        decide(db, corr.id, mod.id, approve=True)
    db.expire_all()
    assert [(entry.person_id, entry.role) for entry in db.get(type(movie), movie.id).people_roles] == [(b.id, 'producer')]
    

def test_credits_validate_ids_and_duplicate(db, user_factory, movie_factory):
    author = user_factory(score=300)
    movie = movie_factory(status='approved')
    p = _person(db, 'Peter')
    for value in [ [{'person_id': 999999, 'role': 'actor'}],
                   [{'person_id': p.id, 'role': 'actor'}] * 2,
                   [{'person_id': p.id, 'role': ' '}],
                   [{'person_id': True, 'role': 'actor'}] ]:
            with pytest.raises(CorrectionError):
                propose(db, movie.id, author.id, {'people_roles': value})
                

def test_promotion_gives_moderator_role_without_separate_grants(db, user_factory):
    admin = user_factory(role="admin")
    regular = user_factory()
    promoted = update_user_role(db, regular.id, UserRole.MODERATOR, admin.id)
    assert promoted.role == UserRole.MODERATOR.value
    db.refresh(promoted)
    assert promoted.role == "moderator"
    
    
def test_role_guard_allows_moderator_and_admin_only(db, user_factory):
    from fastapi import HTTPException
    from app.api.dependencies.auth import require_role
    guard = require_role(UserRole.MODERATOR, UserRole.ADMIN)
    assert guard(user_factory(role="moderator")).role == "moderator"
    assert guard(user_factory(role="admin")).role == "admin"
    with pytest.raises(HTTPException) as error:
        guard(user_factory(role="user"))
    assert error.value.status_code == 403