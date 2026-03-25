"""Sync orchestrator — runs all source syncs and logs results."""

import logging
import sys
from datetime import datetime

from sqlalchemy.orm import Session

from raz_fitness.config import Settings, get_settings
from raz_fitness.db import get_session_factory, init_db
from raz_fitness.models import SyncLog
from raz_fitness.sources.function_health import sync_function_health
from raz_fitness.sources.garmin import sync_garmin
from raz_fitness.sources.oura import sync_oura
from raz_fitness.sources.repcount import sync_repcount
from raz_fitness.utils import setup_logging

logger = logging.getLogger(__name__)

def get_sources():
    """Return the list of (name, sync_fn) tuples. Resolved at call time for testability."""
    return [
        ("oura", sync_oura),
        ("garmin", sync_garmin),
        ("repcount", sync_repcount),
        ("function_health", sync_function_health),
    ]


def log_sync_result(
    session: Session,
    source: str,
    status: str,
    records: int = 0,
    error: str | None = None,
) -> None:
    """Record a sync result to the SyncLog table."""
    log = SyncLog(
        source=source,
        sync_time=datetime.utcnow(),
        status=status,
        records_fetched=records,
        error_message=error,
    )
    session.add(log)


def run_daily_sync(settings: Settings | None = None) -> dict[str, str]:
    """Run all source syncs. Returns a dict of source -> status.

    Continues on individual source failure so one broken source
    doesn't block the others.
    """
    settings = settings or get_settings()
    init_db(settings.database_url)
    factory = get_session_factory(settings.database_url)

    results = {}

    for source_name, sync_fn in get_sources():
        session = factory()
        try:
            logger.info("Starting sync: %s", source_name)
            count = sync_fn(session, settings)
            log_sync_result(session, source_name, "success", records=count)
            session.commit()
            results[source_name] = "success"
            logger.info("Sync complete: %s (%d records)", source_name, count)
        except Exception as e:
            session.rollback()
            # Open a fresh session just to log the error
            error_session = factory()
            try:
                log_sync_result(error_session, source_name, "error", error=str(e))
                error_session.commit()
            except Exception:
                error_session.rollback()
            finally:
                error_session.close()
            results[source_name] = f"error: {e}"
            logger.error("Sync failed: %s — %s", source_name, e)
        finally:
            session.close()

    return results


def main() -> None:
    """CLI entry point."""
    setup_logging()
    logger.info("Starting daily health sync")
    results = run_daily_sync()

    successes = sum(1 for v in results.values() if v == "success")
    failures = len(results) - successes
    logger.info("Sync finished: %d success, %d failed", successes, failures)

    for source, status in results.items():
        logger.info("  %s: %s", source, status)

    if successes == 0 and failures > 0:
        logger.error("All sources failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
