# BMovieDB Backend Tests

## Quick Business Logic Tests

From the `backend` directory, in the project's virtual environment:

```powershell
python -m pip install pytest pytest-cov
python -m pytest -q
python -m pytest --cov=app.services.trust_service --cov=app.services.moderation_service --cov-report=term-missing
```

Tests in `tests/` use a separate in-memory SQLite database (`:memory:`). They do not connect to the `bmoviedb-postgres` container or modify application data. `conftest.py` sets test values for `DATABASE_URL` and `JWT_SECRET_KEY`.

### Scope
- Points calculation, idempotency, trust thresholds, negative balance prevention, and rollback;
- Approving/rejecting movies and awarding points;
- Regression: saving decisions for movies without an author;
- Rolling back the movie status if point calculation fails.

### Limitations
SQLite **does not implement the locking semantics of PostgreSQL `SELECT FOR UPDATE`**. These tests do not demonstrate resistance to transaction races. Before deployment, add separate integration tests using a test PostgreSQL database, Alembic migrations, and HTTP requests (JWT, roles, 401/403/404/409). Do not use the main `bmoviedb` database for integration tests that write data.

### API Cleanup
Updated the security of cast operations, made ratings and reviews available only for approved movies, improved exception handling in moderation, and fixed errors found in trust-point calculation. The next refactoring phase is to distinguish public and moderator schemas, add pagination to all lists, improve validation errors and OpenAPI documentation, and standardize response status codes.
