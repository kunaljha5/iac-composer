"""Database engine, session factory, and helpers."""
from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings

# check_same_thread=False is required so the SQLite connection can be shared
# across FastAPI's worker threads.
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Base class for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables, then apply lightweight in-place column migrations.

    Import models first so they register on Base.metadata.
    """
    from backend import models  # noqa: F401  (ensures models are registered)

    Base.metadata.create_all(bind=engine)
    _apply_lightweight_migrations()


# Columns added after the initial release. SQLite supports ADD COLUMN, which lets
# us evolve the schema without a full migration tool while preserving existing rows.
_ADDED_COLUMNS: dict[str, dict[str, str]] = {
    "project": {"iac_tools": "JSON DEFAULT '[]'"},
}


def _apply_lightweight_migrations() -> None:
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if not inspector.has_table(table):
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))