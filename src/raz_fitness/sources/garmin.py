"""Garmin Connect client for running activity data."""

import json
import logging
from datetime import date

from sqlalchemy.orm import Session

from raz_fitness.config import Settings, get_settings
from raz_fitness.db import upsert_record
from raz_fitness.models import GarminActivity
from raz_fitness.utils import yesterday

logger = logging.getLogger(__name__)

RUNNING_TYPE_KEYS = {"running", "trail_running", "track_running", "treadmill_running"}


class GarminClient:
    """Wrapper around the garminconnect library."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._api = None

    def login(self) -> None:
        """Authenticate with Garmin Connect."""
        from garminconnect import Garmin

        self._api = Garmin(self.settings.garmin_email, self.settings.garmin_password)
        self._api.login()
        logger.info("Garmin Connect login successful")

    def fetch_activities(self, start_date: date, end_date: date) -> list[dict]:
        """Fetch activities for a date range from Garmin Connect."""
        if self._api is None:
            self.login()
        activities = self._api.get_activities_by_date(
            start_date.isoformat(), end_date.isoformat()
        )
        return activities or []

    def fetch_running_activities(self, start_date: date, end_date: date) -> list[dict]:
        """Fetch only running activities for a date range."""
        all_activities = self.fetch_activities(start_date, end_date)
        return filter_running_activities(all_activities)


def filter_running_activities(activities: list[dict]) -> list[dict]:
    """Filter activities to only include running types."""
    return [
        a for a in activities
        if a.get("activityType", {}).get("typeKey", "") in RUNNING_TYPE_KEYS
    ]


def calculate_avg_pace(distance_m: float, duration_s: float) -> float | None:
    """Calculate average pace in min/km from distance (meters) and duration (seconds)."""
    if not distance_m or distance_m <= 0:
        return None
    return (duration_s / 60) / (distance_m / 1000)


def parse_garmin_activity(raw: dict) -> dict:
    """Parse a Garmin activity dict into GarminActivity model fields."""
    activity_type = raw.get("activityType", {}).get("typeKey", "unknown")
    distance = raw.get("distance")
    duration = raw.get("duration")

    return {
        "date": date.fromisoformat(raw["startTimeLocal"][:10]),
        "activity_type": activity_type,
        "name": raw.get("activityName"),
        "distance": distance,
        "duration": duration,
        "avg_pace": calculate_avg_pace(distance or 0, duration or 0),
        "avg_hr": raw.get("averageHR"),
        "max_hr": raw.get("maxHR"),
        "calories": raw.get("calories"),
        "elevation_gain": raw.get("elevationGain"),
        "avg_cadence": raw.get("averageRunningCadenceInStepsPerMinute"),
        "vo2_max": raw.get("vO2MaxValue"),
        "raw_json": json.dumps(raw),
    }


def sync_garmin(
    session: Session,
    settings: Settings | None = None,
    client: GarminClient | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> int:
    """Sync Garmin running data to the database. Returns records upserted.

    Defaults to yesterday if no date range is provided.
    """
    client = client or GarminClient(settings)
    start = start_date or yesterday()
    end = end_date or start
    total = 0

    running = client.fetch_running_activities(start, end)
    for activity in running:
        activity_id = str(activity.get("activityId", ""))
        if not activity_id:
            continue
        parsed = parse_garmin_activity(activity)
        upsert_record(session, GarminActivity, {"activity_id": activity_id}, parsed)
        total += 1

    logger.info("Garmin: %d running activities synced", total)
    return total
