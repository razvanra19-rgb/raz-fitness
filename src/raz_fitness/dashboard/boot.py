"""Bootstrap logic for the dashboard — ensures DB exists and is seeded."""

import logging

from raz_fitness.config import get_settings
from raz_fitness.db import init_db, table_exists

logger = logging.getLogger(__name__)

_booted = False


def ensure_db() -> None:
    """Initialize the database and seed with sample data if empty.

    Only runs once per process (cached via module-level flag).
    """
    global _booted
    if _booted:
        return

    settings = get_settings()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    init_db(settings.database_url)

    # If oura_sleep table is empty, seed with sample data for demo
    if _is_empty(settings.database_url):
        logger.info("Database is empty — seeding with sample data for demo")
        from raz_fitness.seed import seed_all
        results = seed_all(days=30, clear=False)
        logger.info("Seeded: %s", results)

    _booted = True


def _is_empty(database_url: str) -> bool:
    """Check if the database has any data."""
    if not table_exists("oura_sleep", database_url):
        return True
    from sqlalchemy import create_engine, text
    engine = create_engine(database_url)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM oura_sleep"))
        return result.scalar() == 0
