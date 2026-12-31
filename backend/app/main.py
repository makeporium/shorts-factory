from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import ensure_directories
from app.database.session import Base, engine, SessionLocal
from app.database.seed import seed_database
from app.models import *  # noqa: F401,F403
from app.api import dashboard, channels, topics, settings, production, scripts, assets, videos, batches, footage


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_directories()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Shorts Factory API",
    description="Local YouTube Shorts production backend.",
    version="0.3.0",
    lifespan=lifespan,
)

frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_origin, "http://127.0.0.1:5173", "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(channels.router)
app.include_router(topics.router)
app.include_router(settings.router)
app.include_router(scripts.router)
app.include_router(assets.router)
app.include_router(footage.router)
app.include_router(videos.router)
app.include_router(batches.router)
app.include_router(production.router)


@app.get("/")
def root():
    return {"app": "Shorts Factory", "version": "0.3.0", "docs": "/docs"}
