"""Database setup, session management, and common operations."""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from raz_fitness.config import get_settings
from raz_fitness.models import Base

logger = logging.getLogger(__name__)

_engine = None
_session_factory = None


def get_engine(database_url: str | None = None):
    global _engine
    if _engine is None or database_url is not None:
        url = database_url or get_settings().database_url
        _engine = create_engine(url, echo=False)
    return _engine


def get_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None or database_url is not None:
        engine = get_engine(database_url)
        _session_factory = sessionmaker(bind=engine)
    return _session_factory


def init_db(database_url: str | None = None) -> None:
    """Create all tables if they don't exist."""
    engine = get_engine(database_url)
    Base.metadata.create_all(engine)
    logger.info("Database initialized at %s", engine.url)


def get_db_session(database_url: str | None = None) -> Generator[Session, None, None]:
    """Yield a database session, committing on success or rolling back on error."""
    factory = get_session_factory(database_url)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_globals() -> None:
    """Reset module-level engine and session factory. Used in tests."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None


def table_exists(table_name: str, database_url: str | None = None) -> bool:
    """Check if a table exists in the database."""
    engine = get_engine(database_url)
    inspector = inspect(engine)
    return table_name in inspector.get_table_names()


def upsert_record(session: Session, model_class, lookup: dict, data: dict) -> bool:
    """Insert or update a record. Returns True if a new record was created.

    Args:
        session: SQLAlchemy session.
        model_class: The ORM model class.
        lookup: Dict of fields to match existing records (e.g. {"date": ...}).
        data: Dict of fields to set/update.
    """
    existing = session.query(model_class).filter_by(**lookup).first()
    if existing:
        for key, value in data.items():
            setattr(existing, key, value)
        return False
    else:
        record = model_class(**lookup, **data)
        session.add(record)
        return True
