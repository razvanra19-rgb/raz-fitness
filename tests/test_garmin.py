"""Tests for Garmin Connect integration."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from raz_fitness.config import Settings
from raz_fitness.models import GarminActivity
from raz_fitness.sources.garmin import (
    GarminClient,
    calculate_avg_pace,
    filter_running_activities,
    parse_garmin_activity,
    sync_garmin,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture()
def garmin_settings():
    return Settings(garmin_email="test@example.com", garmin_password="testpass")


@pytest.fixture()
def activities_fixture():
    return load_fixture("garmin_activities.json")


class TestFilterRunningActivities:
    def test_filters_running_only(self, activities_fixture):
        result = filter_running_activities(activities_fixture)
        assert len(result) == 2  # running + trail_running, not cycling
        types = {a["activityType"]["typeKey"] for a in result}
        assert types == {"running", "trail_running"}

    def test_empty_list(self):
        assert filter_running_activities([]) == []

    def test_no_running_activities(self):
        activities = [{"activityType": {"typeKey": "cycling"}}]
        assert filter_running_activities(activities) == []

    def test_handles_missing_activity_type(self):
        activities = [{"activityName": "Unknown"}, {"activityType": {}}]
        assert filter_running_activities(activities) == []


class TestCalculateAvgPace:
    def test_normal_pace(self):
        # 5000m in 1500s = 5min/km
        pace = calculate_avg_pace(5000, 1500)
        assert pace == pytest.approx(5.0)

    def test_zero_distance(self):
        assert calculate_avg_pace(0, 1500) is None

    def test_negative_distance(self):
        assert calculate_avg_pace(-100, 1500) is None


class TestParseGarminActivity:
    def test_parses_running_activity(self, activities_fixture):
        raw = activities_fixture[0]  # Morning Run
        parsed = parse_garmin_activity(raw)

        assert parsed["date"] == date(2025, 1, 15)
        assert parsed["activity_type"] == "running"
        assert parsed["name"] == "Morning Run"
        assert parsed["distance"] == 5123.45
        assert parsed["duration"] == 1560.0
        assert parsed["avg_hr"] == 155
        assert parsed["max_hr"] == 178
        assert parsed["calories"] == 420
        assert parsed["elevation_gain"] == 45.5
        assert parsed["avg_cadence"] == 172.0
        assert parsed["vo2_max"] == 48.5
        assert parsed["avg_pace"] is not None

    def test_parses_trail_run(self, activities_fixture):
        raw = activities_fixture[2]  # Trail Run
        parsed = parse_garmin_activity(raw)
        assert parsed["activity_type"] == "trail_running"
        assert parsed["date"] == date(2025, 1, 16)

    def test_stores_raw_json(self, activities_fixture):
        raw = activities_fixture[0]
        parsed = parse_garmin_activity(raw)
        assert json.loads(parsed["raw_json"]) == raw

    def test_handles_null_fields(self):
        raw = {
            "activityId": 999,
            "activityType": {"typeKey": "running"},
            "startTimeLocal": "2025-01-15 07:00:00",
            "distance": None,
            "duration": None,
            "averageHR": None,
            "maxHR": None,
            "calories": None,
            "elevationGain": None,
            "averageRunningCadenceInStepsPerMinute": None,
            "vO2MaxValue": None,
        }
        parsed = parse_garmin_activity(raw)
        assert parsed["avg_pace"] is None
        assert parsed["avg_hr"] is None


class TestGarminClient:
    def test_fetch_running_activities_filters(self, garmin_settings, activities_fixture):
        client = GarminClient(garmin_settings)
        mock_api = MagicMock()
        mock_api.get_activities_by_date.return_value = activities_fixture
        client._api = mock_api

        result = client.fetch_running_activities(date(2025, 1, 15), date(2025, 1, 16))
        assert len(result) == 2  # Only running + trail_running

    def test_fetch_activities_returns_empty_on_none(self, garmin_settings):
        client = GarminClient(garmin_settings)
        mock_api = MagicMock()
        mock_api.get_activities_by_date.return_value = None
        client._api = mock_api

        result = client.fetch_activities(date(2025, 1, 15), date(2025, 1, 15))
        assert result == []


class TestSyncGarmin:
    def test_full_sync(self, db_session, garmin_settings, activities_fixture):
        mock_client = MagicMock(spec=GarminClient)
        running_only = filter_running_activities(activities_fixture)
        mock_client.fetch_running_activities.return_value = running_only

        with patch("raz_fitness.sources.garmin.yesterday", return_value=date(2025, 1, 15)):
            total = sync_garmin(db_session, garmin_settings, client=mock_client)

        db_session.flush()
        assert total == 2

        activities = db_session.query(GarminActivity).all()
        assert len(activities) == 2
        types = {a.activity_type for a in activities}
        assert types == {"running", "trail_running"}

    def test_sync_idempotent(self, db_session, garmin_settings, activities_fixture):
        mock_client = MagicMock(spec=GarminClient)
        running_only = filter_running_activities(activities_fixture)
        mock_client.fetch_running_activities.return_value = running_only

        with patch("raz_fitness.sources.garmin.yesterday", return_value=date(2025, 1, 15)):
            sync_garmin(db_session, garmin_settings, client=mock_client)
            db_session.flush()
            sync_garmin(db_session, garmin_settings, client=mock_client)
            db_session.flush()

        assert db_session.query(GarminActivity).count() == 2

    def test_sync_no_activities(self, db_session, garmin_settings):
        mock_client = MagicMock(spec=GarminClient)
        mock_client.fetch_running_activities.return_value = []

        with patch("raz_fitness.sources.garmin.yesterday", return_value=date(2025, 1, 15)):
            total = sync_garmin(db_session, garmin_settings, client=mock_client)

        assert total == 0

    def test_sync_skips_activity_without_id(self, db_session, garmin_settings):
        mock_client = MagicMock(spec=GarminClient)
        mock_client.fetch_running_activities.return_value = [
            {"activityType": {"typeKey": "running"}, "startTimeLocal": "2025-01-15 07:00:00"}
        ]

        with patch("raz_fitness.sources.garmin.yesterday", return_value=date(2025, 1, 15)):
            total = sync_garmin(db_session, garmin_settings, client=mock_client)

        assert total == 0
