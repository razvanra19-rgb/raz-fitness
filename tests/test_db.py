"""Tests for database setup and operations."""

from datetime import date, datetime

import pytest
from sqlalchemy import inspect

from raz_fitness.db import get_db_session, init_db, table_exists, upsert_record
from raz_fitness.models import (
    FunctionHealthBiomarker,
    GarminActivity,
    OuraSleep,
    RepCountWorkout,
    SyncLog,
)


class TestInitDb:
    def test_creates_all_tables(self, db_url, db_engine):
        """All expected tables should be created."""
        inspector = inspect(db_engine)
        table_names = inspector.get_table_names()
        expected = [
            "oura_sleep",
            "oura_activity",
            "oura_readiness",
            "garmin_activity",
            "repcount_workout",
            "function_health_biomarker",
            "sync_log",
        ]
        for table in expected:
            assert table in table_names, f"Missing table: {table}"

    def test_init_db_creates_tables_from_url(self, tmp_path):
        """init_db should create tables when given a database URL."""
        url = f"sqlite:///{tmp_path}/fresh.db"
        init_db(url)
        assert table_exists("oura_sleep", url)
        assert table_exists("sync_log", url)

    def test_init_db_idempotent(self, tmp_path):
        """Calling init_db twice should not error."""
        url = f"sqlite:///{tmp_path}/fresh.db"
        init_db(url)
        init_db(url)  # Should not raise
        assert table_exists("oura_sleep", url)


class TestTableExists:
    def test_existing_table(self, db_url, db_engine):
        assert table_exists("oura_sleep", db_url) is True

    def test_nonexistent_table(self, db_url, db_engine):
        assert table_exists("nonexistent_table", db_url) is False


class TestUpsertRecord:
    def test_insert_new_record(self, db_session):
        """Upsert should create a new record when none exists."""
        created = upsert_record(
            db_session,
            OuraSleep,
            lookup={"date": date(2025, 1, 15)},
            data={"total_sleep_duration": 28800, "efficiency": 85},
        )
        db_session.flush()
        assert created is True
        record = db_session.query(OuraSleep).filter_by(date=date(2025, 1, 15)).first()
        assert record is not None
        assert record.total_sleep_duration == 28800
        assert record.efficiency == 85

    def test_update_existing_record(self, db_session):
        """Upsert should update fields when a matching record exists."""
        upsert_record(
            db_session,
            OuraSleep,
            lookup={"date": date(2025, 1, 15)},
            data={"total_sleep_duration": 28800, "efficiency": 85},
        )
        db_session.flush()

        created = upsert_record(
            db_session,
            OuraSleep,
            lookup={"date": date(2025, 1, 15)},
            data={"total_sleep_duration": 30000, "efficiency": 90},
        )
        db_session.flush()

        assert created is False
        record = db_session.query(OuraSleep).filter_by(date=date(2025, 1, 15)).first()
        assert record.total_sleep_duration == 30000
        assert record.efficiency == 90

    def test_upsert_idempotent_no_duplicates(self, db_session):
        """Upserting the same record twice should not create duplicates."""
        for _ in range(3):
            upsert_record(
                db_session,
                OuraSleep,
                lookup={"date": date(2025, 1, 15)},
                data={"total_sleep_duration": 28800},
            )
            db_session.flush()

        count = db_session.query(OuraSleep).filter_by(date=date(2025, 1, 15)).count()
        assert count == 1

    def test_upsert_garmin_activity(self, db_session):
        """Upsert should work with composite lookup keys."""
        created = upsert_record(
            db_session,
            GarminActivity,
            lookup={"activity_id": "abc123"},
            data={
                "date": date(2025, 3, 10),
                "activity_type": "running",
                "distance": 5000.0,
                "duration": 1500.0,
            },
        )
        db_session.flush()
        assert created is True

    def test_upsert_sync_log(self, db_session):
        """SyncLog records should insert correctly."""
        upsert_record(
            db_session,
            SyncLog,
            lookup={"id": 1},
            data={
                "source": "oura",
                "sync_time": datetime(2025, 1, 15, 8, 0, 0),
                "status": "success",
                "records_fetched": 3,
            },
        )
        db_session.flush()
        log = db_session.query(SyncLog).first()
        assert log.source == "oura"
        assert log.records_fetched == 3


class TestGetDbSession:
    def test_session_commits_on_success(self, tmp_path):
        url = f"sqlite:///{tmp_path}/session_test.db"
        init_db(url)
        gen = get_db_session(url)
        session = next(gen)
        session.add(OuraSleep(date=date(2025, 5, 1), efficiency=90))
        try:
            gen.send(None)
        except StopIteration:
            pass
        # Verify committed by opening a new session
        gen2 = get_db_session(url)
        session2 = next(gen2)
        record = session2.query(OuraSleep).first()
        assert record is not None
        assert record.efficiency == 90
        try:
            gen2.send(None)
        except StopIteration:
            pass

    def test_session_rollback_on_exception(self, tmp_path):
        url = f"sqlite:///{tmp_path}/session_test.db"
        init_db(url)
        gen = get_db_session(url)
        session = next(gen)
        session.add(OuraSleep(date=date(2025, 5, 2), efficiency=85))
        # Simulate an error
        try:
            gen.throw(ValueError("test error"))
        except ValueError:
            pass
        # The record should NOT be persisted
        gen2 = get_db_session(url)
        session2 = next(gen2)
        record = session2.query(OuraSleep).filter_by(date=date(2025, 5, 2)).first()
        assert record is None
        try:
            gen2.send(None)
        except StopIteration:
            pass


class TestModelSchema:
    def test_oura_sleep_columns(self, db_engine):
        """OuraSleep should have all expected columns."""
        inspector = inspect(db_engine)
        columns = {col["name"] for col in inspector.get_columns("oura_sleep")}
        expected = {
            "id", "date", "total_sleep_duration", "rem_sleep_duration",
            "deep_sleep_duration", "light_sleep_duration", "awake_time",
            "efficiency", "hr_lowest", "hr_average", "hrv_average",
            "breath_average", "temperature_deviation", "restless_periods",
            "bedtime_start", "bedtime_end", "raw_json",
        }
        assert expected.issubset(columns)

    def test_garmin_activity_columns(self, db_engine):
        inspector = inspect(db_engine)
        columns = {col["name"] for col in inspector.get_columns("garmin_activity")}
        expected = {
            "id", "activity_id", "date", "activity_type", "name",
            "distance", "duration", "avg_pace", "avg_hr", "max_hr",
            "calories", "elevation_gain", "avg_cadence", "vo2_max", "raw_json",
        }
        assert expected.issubset(columns)

    def test_repcount_workout_columns(self, db_engine):
        inspector = inspect(db_engine)
        columns = {col["name"] for col in inspector.get_columns("repcount_workout")}
        expected = {
            "id", "date", "exercise_name", "set_number",
            "reps", "weight", "duration", "volume", "notes",
        }
        assert expected.issubset(columns)

    def test_function_health_biomarker_columns(self, db_engine):
        inspector = inspect(db_engine)
        columns = {col["name"] for col in inspector.get_columns("function_health_biomarker")}
        expected = {
            "id", "test_date", "biomarker_name", "value", "unit",
            "reference_range_low", "reference_range_high", "status",
            "category", "raw_json",
        }
        assert expected.issubset(columns)

    def test_repcount_unique_constraint(self, db_session):
        """RepCountWorkout should enforce uniqueness on (date, exercise_name, set_number)."""
        import sqlalchemy

        record1 = RepCountWorkout(
            date=date(2025, 1, 15), exercise_name="Bench Press",
            set_number=1, reps=10, weight=135.0, volume=1350.0,
        )
        db_session.add(record1)
        db_session.flush()

        record2 = RepCountWorkout(
            date=date(2025, 1, 15), exercise_name="Bench Press",
            set_number=1, reps=12, weight=135.0, volume=1620.0,
        )
        db_session.add(record2)
        with pytest.raises(sqlalchemy.exc.IntegrityError):
            db_session.flush()

    def test_biomarker_unique_constraint(self, db_session):
        """FunctionHealthBiomarker should enforce uniqueness on (test_date, biomarker_name)."""
        import sqlalchemy

        record1 = FunctionHealthBiomarker(
            test_date=date(2025, 1, 15), biomarker_name="LDL Cholesterol",
            value=95.0, unit="mg/dL",
        )
        db_session.add(record1)
        db_session.flush()

        record2 = FunctionHealthBiomarker(
            test_date=date(2025, 1, 15), biomarker_name="LDL Cholesterol",
            value=100.0, unit="mg/dL",
        )
        db_session.add(record2)
        with pytest.raises(sqlalchemy.exc.IntegrityError):
            db_session.flush()
