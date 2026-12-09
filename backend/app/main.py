"""FastAPI entry point for AGENT TRIO — The Production Desk."""

from contextlib import asynccontextmanager
import os
from pathlib import Path
from threading import Lock
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import Base, SessionLocal, engine, ensure_sqlite_migrations
from app.routers import dashboard, events
from app.seed import seed_demo_data_if_empty

_init_lock = Lock()
_db_initialized = False


def initialize_database_once() -> None:
    global _db_initialized
    if _db_initialized:
        return
    with _init_lock:
        if _db_initialized:
            return
        Base.metadata.create_all(bind=engine)
        ensure_sqlite_migrations(engine)
        db = SessionLocal()
        try:
            seed_demo_data_if_empty(db)
        finally:
            db.close()
        _db_initialized = True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database_once()
    yield


settings = get_settings()

app = FastAPI(
    title="AGENT TRIO — The Production Desk API",
    version="0.2.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def ensure_db_ready(request: Request, call_next):
    if not _db_initialized:
        initialize_database_once()
    return await call_next(request)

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


def _resolve_static_dir() -> Path | None:
    env_dir = os.getenv("STATIC_DIR", "").strip()
    if env_dir:
        candidate = Path(env_dir)
        if (candidate / "index.html").is_file():
            return candidate
    bundled = Path(__file__).resolve().parent.parent / "static"
    if (bundled / "index.html").is_file():
        return bundled
    return None


static_dir = _resolve_static_dir()
if static_dir is not None:
    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        target = (static_dir / full_path).resolve()
        if full_path and target.is_file() and static_dir.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(static_dir / "index.html")
