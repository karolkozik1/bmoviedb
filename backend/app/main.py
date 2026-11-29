from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine
from app.api.routers.movies import router as movies_router
from app.api.routers.genres import router as genres_router
from app.api.routers.people import router as people_router
from app.api.routers.auth import router as auth_router
from app.api.routers.users import router as users_router
from app.api.routers.admin import router as admin_router
from app.api.routers.moderation import router as moderation_router

app = FastAPI(
    title="BMovieDb API",
    description="Backend API for BMovieDb",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(movies_router)
app.include_router(genres_router)
app.include_router(people_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(admin_router)
app.include_router(moderation_router)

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