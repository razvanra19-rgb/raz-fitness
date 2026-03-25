"""Tests for the dashboard data query layer."""

from datetime import date

import pytest

from raz_fitness.dashboard.queries import (
    get_biomarker_categories,
    get_biomarkers,
    get_garmin_runs,
    get_oura_activity,
    get_oura_readiness,
    get_oura_sleep,
    get_repcount_exercises,
    get_repcount_volume_by_date,
    get_repcount_workouts,
)
from raz_fitness.db import init_db, upsert_record
from raz_fitness.models import (
    FunctionHealthBiomarker,
    GarminActivity,
    OuraActivity,
    OuraReadiness,
    OuraSleep,
    RepCountWorkout,
)


@pytest.fixture()
def populated_db(db_url, db_session):
    """Populate a test database with sample data across all tables."""
    init_db(db_url)

    # Oura sleep
    for i, d in enumerate([date(2025, 1, 1), date(2025, 1, 2), date(2025, 1, 3)]):
        upsert_record(db_session, OuraSleep, {"date": d}, {
            "total_sleep_duration": 28800 + i * 600,
            "rem_sleep_duration": 7200,
            "deep_sleep_duration": 5400,
            "light_sleep_duration": 14400,
            "awake_time": 1800,
            "efficiency": 85 + i,
            "hr_lowest": 48 + i,
            "hrv_average": 45 + i,
            "temperature_deviation": 0.1 * i,
        })

    # Oura activity
    for i, d in enumerate([date(2025, 1, 1), date(2025, 1, 2)]):
        upsert_record(db_session, OuraActivity, {"date": d}, {
            "score": 80 + i,
            "steps": 8000 + i * 1000,
            "active_calories": 300 + i * 50,
            "total_calories": 2200 + i * 100,
        })

    # Oura readiness
    upsert_record(db_session, OuraReadiness, {"date": date(2025, 1, 1)}, {
        "score": 82,
        "activity_balance": 75,
        "hrv_balance": 80,
        "recovery_index": 90,
        "resting_heart_rate": 50,
        "sleep_balance": 85,
    })

    # Garmin runs
    for i, d in enumerate([date(2025, 1, 5), date(2025, 1, 8)]):
        upsert_record(db_session, GarminActivity, {"activity_id": f"run_{i}"}, {
            "date": d,
            "activity_type": "running",
            "name": f"Morning Run {i + 1}",
            "distance": 5000.0 + i * 1000,
            "duration": 1500.0 + i * 200,
            "avg_pace": 5.0 - i * 0.1,
            "avg_hr": 155 + i * 5,
            "max_hr": 175 + i * 3,
            "calories": 400 + i * 50,
            "elevation_gain": 50.0 + i * 20,
            "vo2_max": 48.5,
        })

    # RepCount workouts
    for i, exercise in enumerate(["Bench Press", "Squat", "Bench Press"]):
        upsert_record(
            db_session, RepCountWorkout,
            {"date": date(2025, 1, 10) if i < 2 else date(2025, 1, 12),
             "exercise_name": exercise, "set_number": 1},
            {"reps": 10, "weight": 135.0 + i * 45, "volume": 10 * (135.0 + i * 45)},
        )

    # Function Health biomarkers
    for marker, val, low, high, status, cat in [
        ("LDL Cholesterol", 95.0, 0.0, 100.0, "normal", "cardiovascular"),
        ("HDL Cholesterol", 55.0, 40.0, 100.0, "normal", "cardiovascular"),
        ("Glucose", 110.0, 70.0, 100.0, "out_of_range", "metabolic"),
        ("LDL Cholesterol", 105.0, 0.0, 100.0, "out_of_range", "cardiovascular"),
    ]:
        td = date(2025, 1, 15) if val < 100 else date(2025, 7, 15)
        upsert_record(
            db_session, FunctionHealthBiomarker,
            {"test_date": td, "biomarker_name": marker},
            {"value": val, "unit": "mg/dL", "reference_range_low": low,
             "reference_range_high": high, "status": status, "category": cat},
        )

    db_session.commit()
    return db_url


class TestOuraQueries:
    def test_get_oura_sleep(self, populated_db):
        df = get_oura_sleep(populated_db)
        assert len(df) == 3
        assert "total_sleep_duration_hrs" in df.columns
        assert df["total_sleep_duration_hrs"].iloc[0] == pytest.approx(8.0)

    def test_get_oura_sleep_empty(self, db_url, db_engine):
        df = get_oura_sleep(db_url)
        assert df.empty

    def test_get_oura_activity(self, populated_db):
        df = get_oura_activity(populated_db)
        assert len(df) == 2
        assert df["steps"].iloc[0] == 8000

    def test_get_oura_readiness(self, populated_db):
        df = get_oura_readiness(populated_db)
        assert len(df) == 1
        assert df["score"].iloc[0] == 82


class TestGarminQueries:
    def test_get_garmin_runs(self, populated_db):
        df = get_garmin_runs(populated_db)
        assert len(df) == 2
        assert "distance_km" in df.columns
        assert "duration_min" in df.columns
        assert df["distance_km"].iloc[0] == pytest.approx(5.0)

    def test_get_garmin_runs_empty(self, db_url, db_engine):
        df = get_garmin_runs(db_url)
        assert df.empty


class TestRepCountQueries:
    def test_get_repcount_workouts(self, populated_db):
        df = get_repcount_workouts(populated_db)
        assert len(df) == 3

    def test_get_repcount_exercises(self, populated_db):
        exercises = get_repcount_exercises(populated_db)
        assert "Bench Press" in exercises
        assert "Squat" in exercises
        assert len(exercises) == 2

    def test_get_repcount_volume_by_date(self, populated_db):
        df = get_repcount_volume_by_date(populated_db)
        assert not df.empty
        assert "total_volume" in df.columns
        assert "max_weight" in df.columns


class TestFunctionHealthQueries:
    def test_get_biomarkers(self, populated_db):
        df = get_biomarkers(populated_db)
        assert len(df) == 4
        assert "reference_range_low" in df.columns
        assert "reference_range_high" in df.columns

    def test_get_biomarker_categories(self, populated_db):
        categories = get_biomarker_categories(populated_db)
        assert "cardiovascular" in categories
        assert "metabolic" in categories

    def test_get_biomarkers_empty(self, db_url, db_engine):
        df = get_biomarkers(db_url)
        assert df.empty

    def test_biomarker_out_of_range_flagged(self, populated_db):
        df = get_biomarkers(populated_db)
        out_of_range = df[df["status"] == "out_of_range"]
        assert len(out_of_range) == 2
        names = out_of_range["biomarker_name"].tolist()
        assert "Glucose" in names
        assert "LDL Cholesterol" in names
