"""FastAPI entry point for AGENT TRIO — The Production Desk."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine, ensure_sqlite_migrations
from app.routers import dashboard, events
from app.seed import seed_demo_data_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_migrations(engine)
    db = SessionLocal()
    try:
        seed_demo_data_if_empty(db)
    finally:
        db.close()
    yield


settings = get_settings()

app = FastAPI(
    title="AGENT TRIO — The Production Desk API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(events.router)


@app.get("/api/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "service": "agent-trio-backend",
        "demo_mode": settings.is_demo_mode,
        "provider": settings.active_provider_label,
    }
