"""Shared test fixtures."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from raz_fitness import db as db_module
from raz_fitness.models import Base


@pytest.fixture()
def db_url(tmp_path):
    """Return a SQLite URL pointing to a temporary database."""
    return f"sqlite:///{tmp_path}/test.db"


@pytest.fixture()
def db_engine(db_url):
    """Create a fresh test database engine."""
    engine = create_engine(db_url, echo=False)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    """Yield a database session for testing, rolling back after each test."""
    session_factory = sessionmaker(bind=db_engine)
    session = session_factory()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def _reset_db_globals():
    """Reset db module globals between tests so each test gets a clean state."""
    db_module.reset_globals()
    yield
    db_module.reset_globals()
