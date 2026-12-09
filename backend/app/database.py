"""SQLite database engine, session management, and safe development migrations."""

from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def ensure_sqlite_migrations(target_engine: Engine) -> None:
    """Safely add new columns to existing SQLite tables without deleting data."""
    if not str(target_engine.url).startswith("sqlite"):
        return

    with target_engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(events)")).fetchall()
        if not rows:
            return

        existing_cols = {row[1] for row in rows}
        if "venue_name" not in existing_cols:
            conn.execute(
                text("ALTER TABLE events ADD COLUMN venue_name VARCHAR(200) NOT NULL DEFAULT ''")
            )
            conn.execute(
                text("UPDATE events SET venue_name = location WHERE venue_name = ''")
            )
        if "additional_notes" not in existing_cols:
            conn.execute(
                text("ALTER TABLE events ADD COLUMN additional_notes TEXT NOT NULL DEFAULT ''")
            )
        if "updated_at" not in existing_cols:
            conn.execute(text("ALTER TABLE events ADD COLUMN updated_at DATETIME"))
            conn.execute(
                text("UPDATE events SET updated_at = created_at WHERE updated_at IS NULL")
            )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
