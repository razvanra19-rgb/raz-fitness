"""Sync orchestrator — runs all source syncs and logs results."""

import argparse
import logging
import sys
from datetime import date, datetime, timezone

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
        sync_time=datetime.now(timezone.utc),
        status=status,
        records_fetched=records,
        error_message=error,
    )
    session.add(log)


def run_daily_sync(
    settings: Settings | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, str]:
    """Run all source syncs. Returns a dict of source -> status.

    Args:
        settings: App settings. Uses defaults if None.
        start_date: Start of date range for backfill. Defaults to yesterday.
        end_date: End of date range for backfill. Defaults to start_date.

    Continues on individual source failure so one broken source
    doesn't block the others.
    """
    settings = settings or get_settings()
    init_db(settings.database_url)
    factory = get_session_factory(settings.database_url)

    # Build kwargs for sources that support date ranges
    date_kwargs: dict[str, date] = {}
    if start_date is not None:
        date_kwargs["start_date"] = start_date
    if end_date is not None:
        date_kwargs["end_date"] = end_date

    # Sources that accept date range params
    date_aware_sources = {"oura", "garmin"}

    results = {}

    for source_name, sync_fn in get_sources():
        session = factory()
        try:
            logger.info("Starting sync: %s", source_name)
            kwargs: dict = {"session": session, "settings": settings}
            if source_name in date_aware_sources:
                kwargs.update(date_kwargs)
            count = sync_fn(**kwargs)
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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="raz-fitness",
        description="Sync health data from Oura, Garmin, RepCount, and Function Health.",
    )
    parser.add_argument(
        "--start-date",
        type=date.fromisoformat,
        default=None,
        help="Start date for backfill (ISO format, e.g. 2025-01-01). Defaults to yesterday.",
    )
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=None,
        help="End date for backfill (ISO format, e.g. 2025-03-01). Defaults to start date.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    args = parse_args(argv)
    setup_logging()
    logger.info("Starting daily health sync")
    results = run_daily_sync(
        start_date=args.start_date,
        end_date=args.end_date,
    )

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
