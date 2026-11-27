"""SQLite access through SQLAlchemy.

The engine is created in init_db() rather than at import time so tests can
point DATABASE_URL at a temporary file before the app starts.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = None
SessionLocal: sessionmaker[Session] | None = None

# Columns added after the first release. create_all() creates missing tables
# but never alters an existing one, so an older jobmatch.db needs these.
ADDED_JOB_COLUMNS = {
    "source": "VARCHAR(40) NOT NULL DEFAULT 'synthetic'",
    "external_id": "VARCHAR(200)",
    "source_url": "TEXT",
    "apply_url": "TEXT",
    "salary_label": "VARCHAR(200)",
    "fetched_at": "DATETIME",
    "publisher": "VARCHAR(120)",
    "skills_inferred": "BOOLEAN NOT NULL DEFAULT 0",
}


class Base(DeclarativeBase):
    pass


def _sqlite_file(url: str) -> Path | None:
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return None
    location = url[len(prefix) :]
    if location == ":memory:" or not location:
        return None
    return Path(location)


def init_db() -> None:
    """Create the engine, the data folder, and any missing tables."""
    global engine, SessionLocal

    # Import models so their tables are registered on Base.metadata.
    from app import models  # noqa: F401

    settings = get_settings()
    sqlite_path = _sqlite_file(settings.database_url)
    if sqlite_path is not None:
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(settings.database_url, connect_args=connect_args)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    _add_missing_job_columns()


def _add_missing_job_columns() -> None:
    existing = {column["name"] for column in inspect(engine).get_columns("jobs")}
    missing = {name: ddl for name, ddl in ADDED_JOB_COLUMNS.items() if name not in existing}
    if not missing:
        return
    with engine.begin() as connection:
        for name, ddl in missing.items():
            connection.execute(text(f"ALTER TABLE jobs ADD COLUMN {name} {ddl}"))


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
