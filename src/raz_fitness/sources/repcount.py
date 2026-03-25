"""RepCount CSV import for strength workout data."""

import csv
import logging
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from raz_fitness.config import Settings, get_settings
from raz_fitness.db import upsert_record
from raz_fitness.models import RepCountWorkout

logger = logging.getLogger(__name__)


def parse_csv(file_path: Path) -> list[dict]:
    """Parse a RepCount CSV export into a list of workout set dicts.

    Expected columns: Date, Exercise, Set, Reps, Weight (lbs), Duration (s), Notes
    """
    records = []
    with open(file_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):  # start=2 for header offset
            try:
                exercise = row.get("Exercise", "").strip()
                if not exercise:
                    logger.warning("Row %d: missing exercise name, skipping", row_num)
                    continue

                date_str = row.get("Date", "").strip()
                if not date_str:
                    logger.warning("Row %d: missing date, skipping", row_num)
                    continue

                workout_date = _parse_date(date_str)
                set_number = int(row.get("Set", 0))
                reps = _parse_int(row.get("Reps"))
                weight = _parse_float(row.get("Weight (lbs)"))
                duration = _parse_float(row.get("Duration (s)"))
                notes = row.get("Notes", "").strip() or None

                volume = None
                if reps is not None and weight is not None:
                    volume = reps * weight

                records.append({
                    "date": workout_date,
                    "exercise_name": exercise,
                    "set_number": set_number,
                    "reps": reps,
                    "weight": weight,
                    "duration": duration,
                    "volume": volume,
                    "notes": notes,
                })
            except (ValueError, KeyError) as e:
                logger.warning("Row %d: parse error (%s), skipping", row_num, e)
                continue

    return records


def _parse_date(s: str) -> date:
    """Parse a date string, supporting YYYY-MM-DD and MM/DD/YYYY formats."""
    s = s.strip()
    if "/" in s:
        parts = s.split("/")
        return date(int(parts[2]), int(parts[0]), int(parts[1]))
    return date.fromisoformat(s)


def _parse_int(s: str | None) -> int | None:
    if not s or not s.strip():
        return None
    return int(s.strip())


def _parse_float(s: str | None) -> float | None:
    if not s or not s.strip():
        return None
    return float(s.strip())


def get_unprocessed_csvs(csv_dir: Path) -> list[Path]:
    """Find CSV files that haven't been processed yet."""
    if not csv_dir.exists():
        return []
    return sorted(
        p for p in csv_dir.glob("*.csv")
        if not p.with_suffix(".csv.processed").exists()
    )


def mark_processed(file_path: Path) -> None:
    """Mark a CSV file as processed by creating a .processed marker file."""
    marker = file_path.with_suffix(".csv.processed")
    marker.touch()


def sync_repcount(session: Session, settings: Settings | None = None) -> int:
    """Import any unprocessed RepCount CSVs into the database. Returns records upserted."""
    settings = settings or get_settings()
    csv_dir = settings.repcount_csv_dir
    total = 0

    csv_files = get_unprocessed_csvs(csv_dir)
    if not csv_files:
        logger.info("RepCount: no new CSV files to process")
        return 0

    for csv_file in csv_files:
        logger.info("RepCount: processing %s", csv_file.name)
        records = parse_csv(csv_file)
        for record in records:
            lookup = {
                "date": record["date"],
                "exercise_name": record["exercise_name"],
                "set_number": record["set_number"],
            }
            data = {
                "reps": record["reps"],
                "weight": record["weight"],
                "duration": record["duration"],
                "volume": record["volume"],
                "notes": record["notes"],
            }
            upsert_record(session, RepCountWorkout, lookup, data)
            total += 1

        mark_processed(csv_file)
        logger.info("RepCount: %d sets imported from %s", len(records), csv_file.name)

    return total
