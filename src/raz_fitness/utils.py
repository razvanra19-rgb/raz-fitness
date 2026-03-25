"""Shared helpers for date ranges, logging setup, and retries."""

import logging
import sys
from datetime import date, timedelta


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logger with a clean format."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def yesterday() -> date:
    """Return yesterday's date."""
    return date.today() - timedelta(days=1)


def date_range(start: date, end: date) -> str:
    """Format a date range for logging."""
    return f"{start.isoformat()} to {end.isoformat()}"
