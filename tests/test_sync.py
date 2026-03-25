"""Tests for the sync orchestrator."""

from datetime import date
from unittest.mock import patch

import pytest

from raz_fitness.config import Settings
from raz_fitness.db import get_session_factory, init_db
from raz_fitness.models import (
    OuraSleep,
    SyncLog,
)
from raz_fitness.sync import log_sync_result, run_daily_sync


@pytest.fixture()
def sync_settings(tmp_path):
    db_path = tmp_path / "test.db"
    return Settings(
        database_path=db_path,
        repcount_csv_dir=tmp_path / "repcount",
    )


@pytest.fixture()
def init_sync_db(sync_settings):
    init_db(sync_settings.database_url)
    return sync_settings


class TestLogSyncResult:
    def test_logs_success(self, db_session):
        log_sync_result(db_session, "oura", "success", records=5)
        db_session.flush()
        log = db_session.query(SyncLog).first()
        assert log.source == "oura"
        assert log.status == "success"
        assert log.records_fetched == 5
        assert log.error_message is None

    def test_logs_error(self, db_session):
        log_sync_result(db_session, "garmin", "error", error="Connection refused")
        db_session.flush()
        log = db_session.query(SyncLog).first()
        assert log.source == "garmin"
        assert log.status == "error"
        assert log.error_message == "Connection refused"


class TestRunDailySync:
    def test_all_sources_succeed(self, init_sync_db):
        settings = init_sync_db

        with (
            patch("raz_fitness.sync.sync_oura", return_value=3),
            patch("raz_fitness.sync.sync_garmin", return_value=1),
            patch("raz_fitness.sync.sync_repcount", return_value=10),
            patch("raz_fitness.sync.sync_function_health", return_value=7),
        ):
            results = run_daily_sync(settings)

        assert results["oura"] == "success"
        assert results["garmin"] == "success"
        assert results["repcount"] == "success"
        assert results["function_health"] == "success"

        # Check sync logs were created
        factory = get_session_factory(settings.database_url)
        session = factory()
        logs = session.query(SyncLog).all()
        assert len(logs) == 4
        assert all(log.status == "success" for log in logs)
        session.close()

    def test_one_source_fails_others_continue(self, init_sync_db):
        settings = init_sync_db

        with (
            patch("raz_fitness.sync.sync_oura", side_effect=Exception("API down")),
            patch("raz_fitness.sync.sync_garmin", return_value=1),
            patch("raz_fitness.sync.sync_repcount", return_value=5),
            patch("raz_fitness.sync.sync_function_health", return_value=0),
        ):
            results = run_daily_sync(settings)

        assert "error" in results["oura"]
        assert results["garmin"] == "success"
        assert results["repcount"] == "success"
        assert results["function_health"] == "success"

        # Error should be logged
        factory = get_session_factory(settings.database_url)
        session = factory()
        error_log = session.query(SyncLog).filter_by(source="oura", status="error").first()
        assert error_log is not None
        assert "API down" in error_log.error_message
        session.close()

    def test_all_sources_fail(self, init_sync_db):
        settings = init_sync_db

        with (
            patch("raz_fitness.sync.sync_oura", side_effect=Exception("fail1")),
            patch("raz_fitness.sync.sync_garmin", side_effect=Exception("fail2")),
            patch("raz_fitness.sync.sync_repcount", side_effect=Exception("fail3")),
            patch("raz_fitness.sync.sync_function_health", side_effect=Exception("fail4")),
        ):
            results = run_daily_sync(settings)

        assert all("error" in v for v in results.values())

    def test_partial_failure_preserves_successful_data(self, init_sync_db):
        settings = init_sync_db

        def mock_oura_sync(session, settings):
            from raz_fitness.db import upsert_record
            from raz_fitness.models import OuraSleep
            upsert_record(session, OuraSleep, {"date": date(2025, 1, 15)}, {"efficiency": 88})
            return 1

        with (
            patch("raz_fitness.sync.sync_oura", side_effect=mock_oura_sync),
            patch("raz_fitness.sync.sync_garmin", side_effect=Exception("fail")),
            patch("raz_fitness.sync.sync_repcount", return_value=0),
            patch("raz_fitness.sync.sync_function_health", return_value=0),
        ):
            results = run_daily_sync(settings)

        assert results["oura"] == "success"
        assert "error" in results["garmin"]

        # Oura data should be persisted despite Garmin failure
        factory = get_session_factory(settings.database_url)
        session = factory()
        sleep = session.query(OuraSleep).first()
        assert sleep is not None
        assert sleep.efficiency == 88
        session.close()

    def test_sync_creates_logs_for_each_source(self, init_sync_db):
        settings = init_sync_db

        with (
            patch("raz_fitness.sync.sync_oura", return_value=0),
            patch("raz_fitness.sync.sync_garmin", return_value=0),
            patch("raz_fitness.sync.sync_repcount", return_value=0),
            patch("raz_fitness.sync.sync_function_health", return_value=0),
        ):
            run_daily_sync(settings)

        factory = get_session_factory(settings.database_url)
        session = factory()
        sources = {log.source for log in session.query(SyncLog).all()}
        assert sources == {"oura", "garmin", "repcount", "function_health"}
        session.close()
