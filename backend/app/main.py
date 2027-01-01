from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.rate_limit import limiter
from app.db.session import engine
from app.api.routers.movies import router as movies_router
from app.api.routers.genres import router as genres_router
from app.api.routers.people import router as people_router
from app.api.routers.auth import router as auth_router
from app.api.routers.users import router as users_router
from app.api.routers.admin import router as admin_router
from app.api.routers.moderation import router as moderation_router
from app.api.routers.corrections import router as corrections_router
from app.api.routers.person_submissions import router as person_submissions_router

app = FastAPI(
    title="BMovieDb API",
    description="Backend API for BMovieDb",
    version="0.1.0",
)

app.state.limiter = limiter

app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(movies_router)
app.include_router(genres_router)
app.include_router(people_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(admin_router)
app.include_router(moderation_router)
app.include_router(corrections_router)
app.include_router(person_submissions_router)

@app.get("/")
async def root():
    return {"message": "BMovieDb API is running"
    }
    
@app.get("/health")
async def health():
    return {"status": "ok"
    }  
    
@app.get("/health/database")
async def health_database():
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()
        if result == 1:
            return {"status": "ok", "result": result}
        return {"status": "error", "message": "Database connection failed"}