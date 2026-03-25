"""Tests for Oura Ring API integration."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import respx

from raz_fitness.config import Settings
from raz_fitness.models import OuraActivity, OuraReadiness, OuraSleep
from raz_fitness.sources.oura import (
    BASE_URL,
    TOKEN_URL,
    OuraClient,
    parse_activity_record,
    parse_readiness_record,
    parse_sleep_record,
    sync_oura,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture()
def oura_settings():
    return Settings(
        oura_client_id="test_client_id",
        oura_client_secret="test_client_secret",
        oura_access_token="test_access_token",
        oura_refresh_token="test_refresh_token",
    )


@pytest.fixture()
def sleep_fixture():
    return load_fixture("oura_sleep.json")


@pytest.fixture()
def activity_fixture():
    return load_fixture("oura_activity.json")


@pytest.fixture()
def readiness_fixture():
    return load_fixture("oura_readiness.json")


class TestParseSleepRecord:
    def test_parses_all_fields(self, sleep_fixture):
        raw = sleep_fixture["data"][0]
        parsed = parse_sleep_record(raw)

        assert parsed["total_sleep_duration"] == 27000
        assert parsed["rem_sleep_duration"] == 7200
        assert parsed["deep_sleep_duration"] == 5400
        assert parsed["light_sleep_duration"] == 14400
        assert parsed["awake_time"] == 1800
        assert parsed["efficiency"] == 88
        assert parsed["hr_lowest"] == 48
        assert parsed["hr_average"] == 52
        assert parsed["hrv_average"] == 45
        assert parsed["breath_average"] == 14.5
        assert parsed["temperature_deviation"] == -0.2
        assert parsed["restless_periods"] == 3
        assert parsed["bedtime_start"] == "2025-01-14T22:30:00-05:00"
        assert parsed["bedtime_end"] == "2025-01-15T06:45:00-05:00"

    def test_stores_raw_json(self, sleep_fixture):
        raw = sleep_fixture["data"][0]
        parsed = parse_sleep_record(raw)
        assert json.loads(parsed["raw_json"]) == raw

    def test_handles_missing_optional_fields(self):
        raw = {"day": "2025-01-15"}
        parsed = parse_sleep_record(raw)
        assert parsed["total_sleep_duration"] is None
        assert parsed["hr_lowest"] is None
        assert parsed["hrv_average"] is None


class TestParseActivityRecord:
    def test_parses_all_fields(self, activity_fixture):
        raw = activity_fixture["data"][0]
        parsed = parse_activity_record(raw)

        assert parsed["score"] == 82
        assert parsed["steps"] == 9500
        assert parsed["active_calories"] == 450
        assert parsed["total_calories"] == 2200
        assert parsed["sedentary_time"] == 28800
        assert parsed["equivalent_walking_distance"] == 8500

    def test_handles_missing_optional_fields(self):
        raw = {"day": "2025-01-15"}
        parsed = parse_activity_record(raw)
        assert parsed["score"] is None
        assert parsed["steps"] is None


class TestParseReadinessRecord:
    def test_parses_all_fields(self, readiness_fixture):
        raw = readiness_fixture["data"][0]
        parsed = parse_readiness_record(raw)

        assert parsed["score"] == 83
        assert parsed["temperature_deviation"] == -0.15
        assert parsed["temperature_trend_deviation"] == 0.05
        assert parsed["activity_balance"] == 80
        assert parsed["hrv_balance"] == 75
        assert parsed["recovery_index"] == 82
        assert parsed["resting_heart_rate"] == 92
        assert parsed["sleep_balance"] == 78

    def test_handles_missing_contributors(self):
        raw = {"day": "2025-01-15", "score": 80}
        parsed = parse_readiness_record(raw)
        assert parsed["score"] == 80
        assert parsed["activity_balance"] is None


class TestOuraClientTokenRefresh:
    @respx.mock
    def test_refresh_access_token(self, oura_settings):
        respx.post(TOKEN_URL).mock(
            return_value=httpx.Response(
                200,
                json={"access_token": "new_token", "refresh_token": "new_refresh"},
            )
        )
        client = OuraClient(oura_settings)
        new_token = client.refresh_access_token()
        assert new_token == "new_token"
        assert client.access_token == "new_token"

    @respx.mock
    def test_auto_refresh_on_401(self, oura_settings, sleep_fixture):
        # First call returns 401, then token refresh, then successful retry
        route = respx.get(f"{BASE_URL}/sleep")
        route.side_effect = [
            httpx.Response(401, json={"detail": "Unauthorized"}),
            httpx.Response(200, json=sleep_fixture),
        ]
        respx.post(TOKEN_URL).mock(
            return_value=httpx.Response(
                200,
                json={"access_token": "new_token", "refresh_token": "new_refresh"},
            )
        )

        client = OuraClient(oura_settings)
        with httpx.Client() as http:
            data = client.fetch_sleep(date(2025, 1, 15), date(2025, 1, 15), http)
        assert len(data) == 1


class TestOuraClientFetch:
    @respx.mock
    def test_fetch_sleep(self, oura_settings, sleep_fixture):
        respx.get(f"{BASE_URL}/sleep").mock(
            return_value=httpx.Response(200, json=sleep_fixture)
        )
        client = OuraClient(oura_settings)
        data = client.fetch_sleep(date(2025, 1, 15), date(2025, 1, 15))
        assert len(data) == 1
        assert data[0]["day"] == "2025-01-15"

    @respx.mock
    def test_fetch_daily_activity(self, oura_settings, activity_fixture):
        respx.get(f"{BASE_URL}/daily_activity").mock(
            return_value=httpx.Response(200, json=activity_fixture)
        )
        client = OuraClient(oura_settings)
        data = client.fetch_daily_activity(date(2025, 1, 15), date(2025, 1, 15))
        assert len(data) == 1
        assert data[0]["steps"] == 9500

    @respx.mock
    def test_fetch_daily_readiness(self, oura_settings, readiness_fixture):
        respx.get(f"{BASE_URL}/daily_readiness").mock(
            return_value=httpx.Response(200, json=readiness_fixture)
        )
        client = OuraClient(oura_settings)
        data = client.fetch_daily_readiness(date(2025, 1, 15), date(2025, 1, 15))
        assert len(data) == 1
        assert data[0]["score"] == 83

    @respx.mock
    def test_fetch_empty_response(self, oura_settings):
        respx.get(f"{BASE_URL}/sleep").mock(
            return_value=httpx.Response(200, json={"data": [], "next_token": None})
        )
        client = OuraClient(oura_settings)
        data = client.fetch_sleep(date(2025, 1, 15), date(2025, 1, 15))
        assert data == []

    @respx.mock
    def test_pagination(self, oura_settings, sleep_fixture):
        page1 = {"data": sleep_fixture["data"], "next_token": "page2_token"}
        page2_record = sleep_fixture["data"][0].copy()
        page2_record["day"] = "2025-01-16"
        page2 = {"data": [page2_record], "next_token": None}

        route = respx.get(f"{BASE_URL}/sleep")
        route.side_effect = [
            httpx.Response(200, json=page1),
            httpx.Response(200, json=page2),
        ]

        client = OuraClient(oura_settings)
        data = client.fetch_sleep(date(2025, 1, 15), date(2025, 1, 16))
        assert len(data) == 2


class TestSyncOura:
    @respx.mock
    def test_full_sync(
        self, db_session, oura_settings, sleep_fixture, activity_fixture, readiness_fixture,
    ):
        respx.get(f"{BASE_URL}/sleep").mock(
            return_value=httpx.Response(200, json=sleep_fixture)
        )
        respx.get(f"{BASE_URL}/daily_activity").mock(
            return_value=httpx.Response(200, json=activity_fixture)
        )
        respx.get(f"{BASE_URL}/daily_readiness").mock(
            return_value=httpx.Response(200, json=readiness_fixture)
        )

        with patch("raz_fitness.sources.oura.yesterday", return_value=date(2025, 1, 15)):
            total = sync_oura(db_session, oura_settings)

        db_session.flush()
        assert total == 3

        sleep = db_session.query(OuraSleep).first()
        assert sleep is not None
        assert sleep.date == date(2025, 1, 15)
        assert sleep.total_sleep_duration == 27000
        assert sleep.efficiency == 88

        activity = db_session.query(OuraActivity).first()
        assert activity is not None
        assert activity.steps == 9500

        readiness = db_session.query(OuraReadiness).first()
        assert readiness is not None
        assert readiness.score == 83

    @respx.mock
    def test_sync_idempotent(
        self, db_session, oura_settings, sleep_fixture, activity_fixture, readiness_fixture,
    ):
        """Running sync twice should not create duplicate records."""
        for endpoint, fixture in [
            ("sleep", sleep_fixture),
            ("daily_activity", activity_fixture),
            ("daily_readiness", readiness_fixture),
        ]:
            respx.get(f"{BASE_URL}/{endpoint}").mock(
                return_value=httpx.Response(200, json=fixture)
            )

        with patch("raz_fitness.sources.oura.yesterday", return_value=date(2025, 1, 15)):
            sync_oura(db_session, oura_settings)
            db_session.flush()
            sync_oura(db_session, oura_settings)
            db_session.flush()

        assert db_session.query(OuraSleep).count() == 1
        assert db_session.query(OuraActivity).count() == 1
        assert db_session.query(OuraReadiness).count() == 1

    @respx.mock
    def test_sync_empty_data(self, db_session, oura_settings):
        """Sync with no data should return 0 and not error."""
        empty = {"data": [], "next_token": None}
        respx.get(f"{BASE_URL}/sleep").mock(return_value=httpx.Response(200, json=empty))
        respx.get(f"{BASE_URL}/daily_activity").mock(return_value=httpx.Response(200, json=empty))
        respx.get(f"{BASE_URL}/daily_readiness").mock(return_value=httpx.Response(200, json=empty))

        with patch("raz_fitness.sources.oura.yesterday", return_value=date(2025, 1, 15)):
            total = sync_oura(db_session, oura_settings)

        assert total == 0
