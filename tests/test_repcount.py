"""Tests for RepCount CSV import."""

import shutil
from datetime import date
from pathlib import Path

from raz_fitness.config import Settings
from raz_fitness.models import RepCountWorkout
from raz_fitness.sources.repcount import (
    get_unprocessed_csvs,
    mark_processed,
    parse_csv,
    sync_repcount,
)

FIXTURES = Path(__file__).parent / "fixtures"


class TestParseCSV:
    def test_parses_all_records(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        assert len(records) == 10

    def test_parses_bench_press_set1(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        bp1 = records[0]
        assert bp1["date"] == date(2025, 1, 15)
        assert bp1["exercise_name"] == "Bench Press"
        assert bp1["set_number"] == 1
        assert bp1["reps"] == 10
        assert bp1["weight"] == 135.0
        assert bp1["volume"] == 1350.0

    def test_calculates_volume(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        # Bench Press set 3: 6 reps * 175 lbs = 1050
        bp3 = records[2]
        assert bp3["volume"] == 1050.0

    def test_handles_notes(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        # Squat set 3 has "Heavy set" note
        squat3 = records[5]
        assert squat3["notes"] == "Heavy set"

    def test_handles_duration_set(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        # Plank has duration instead of reps/weight
        plank = records[6]
        assert plank["exercise_name"] == "Plank"
        assert plank["reps"] is None
        assert plank["weight"] is None
        assert plank["duration"] == 60.0
        assert plank["volume"] is None

    def test_records_without_notes_have_none(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        assert records[0]["notes"] is None

    def test_handles_multiple_dates(self):
        records = parse_csv(FIXTURES / "repcount_export.csv")
        dates = {r["date"] for r in records}
        assert dates == {date(2025, 1, 15), date(2025, 1, 16)}

    def test_handles_malformed_rows(self, tmp_path):
        csv_file = tmp_path / "bad.csv"
        csv_file.write_text(
            "Date,Exercise,Set,Reps,Weight (lbs),Duration (s),Notes\n"
            "not-a-date,Bench,1,10,135,,\n"
            "2025-01-15,Squat,1,10,185,,\n"
        )
        records = parse_csv(csv_file)
        assert len(records) == 1  # Only the valid row
        assert records[0]["exercise_name"] == "Squat"

    def test_empty_csv(self, tmp_path):
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("Date,Exercise,Set,Reps,Weight (lbs),Duration (s),Notes\n")
        records = parse_csv(csv_file)
        assert records == []

    def test_missing_exercise_skipped(self, tmp_path):
        csv_file = tmp_path / "no_exercise.csv"
        csv_file.write_text(
            "Date,Exercise,Set,Reps,Weight (lbs),Duration (s),Notes\n"
            "2025-01-15,,1,10,135,,\n"
        )
        records = parse_csv(csv_file)
        assert records == []

    def test_mm_dd_yyyy_date_format(self, tmp_path):
        csv_file = tmp_path / "us_dates.csv"
        csv_file.write_text(
            "Date,Exercise,Set,Reps,Weight (lbs),Duration (s),Notes\n"
            "01/15/2025,Bench Press,1,10,135,,\n"
        )
        records = parse_csv(csv_file)
        assert len(records) == 1
        assert records[0]["date"] == date(2025, 1, 15)


class TestGetUnprocessedCSVs:
    def test_finds_csv_files(self, tmp_path):
        (tmp_path / "workout1.csv").touch()
        (tmp_path / "workout2.csv").touch()
        result = get_unprocessed_csvs(tmp_path)
        assert len(result) == 2

    def test_excludes_processed_files(self, tmp_path):
        (tmp_path / "workout1.csv").touch()
        (tmp_path / "workout1.csv.processed").touch()
        (tmp_path / "workout2.csv").touch()
        result = get_unprocessed_csvs(tmp_path)
        assert len(result) == 1
        assert result[0].name == "workout2.csv"

    def test_nonexistent_directory(self, tmp_path):
        result = get_unprocessed_csvs(tmp_path / "nonexistent")
        assert result == []

    def test_ignores_non_csv_files(self, tmp_path):
        (tmp_path / "notes.txt").touch()
        (tmp_path / "workout.csv").touch()
        result = get_unprocessed_csvs(tmp_path)
        assert len(result) == 1


class TestMarkProcessed:
    def test_creates_marker_file(self, tmp_path):
        csv_file = tmp_path / "workout.csv"
        csv_file.touch()
        mark_processed(csv_file)
        assert (tmp_path / "workout.csv.processed").exists()


class TestSyncRepcount:
    def test_full_sync(self, db_session, tmp_path):
        csv_dir = tmp_path / "repcount"
        csv_dir.mkdir()
        shutil.copy(FIXTURES / "repcount_export.csv", csv_dir / "workout.csv")

        settings = Settings(repcount_csv_dir=csv_dir)
        total = sync_repcount(db_session, settings)
        db_session.flush()

        assert total == 10
        assert db_session.query(RepCountWorkout).count() == 10

        # Verify a specific record
        bp1 = db_session.query(RepCountWorkout).filter_by(
            exercise_name="Bench Press", set_number=1, date=date(2025, 1, 15)
        ).first()
        assert bp1 is not None
        assert bp1.reps == 10
        assert bp1.weight == 135.0
        assert bp1.volume == 1350.0

    def test_marks_file_as_processed(self, db_session, tmp_path):
        csv_dir = tmp_path / "repcount"
        csv_dir.mkdir()
        shutil.copy(FIXTURES / "repcount_export.csv", csv_dir / "workout.csv")

        settings = Settings(repcount_csv_dir=csv_dir)
        sync_repcount(db_session, settings)

        assert (csv_dir / "workout.csv.processed").exists()

    def test_skips_already_processed(self, db_session, tmp_path):
        csv_dir = tmp_path / "repcount"
        csv_dir.mkdir()
        shutil.copy(FIXTURES / "repcount_export.csv", csv_dir / "workout.csv")
        (csv_dir / "workout.csv.processed").touch()

        settings = Settings(repcount_csv_dir=csv_dir)
        total = sync_repcount(db_session, settings)
        assert total == 0

    def test_no_csv_files(self, db_session, tmp_path):
        csv_dir = tmp_path / "repcount"
        csv_dir.mkdir()
        settings = Settings(repcount_csv_dir=csv_dir)
        total = sync_repcount(db_session, settings)
        assert total == 0

    def test_idempotent_reimport(self, db_session, tmp_path):
        """Re-importing the same data should update, not duplicate."""
        csv_dir = tmp_path / "repcount"
        csv_dir.mkdir()
        shutil.copy(FIXTURES / "repcount_export.csv", csv_dir / "workout1.csv")

        settings = Settings(repcount_csv_dir=csv_dir)
        sync_repcount(db_session, settings)
        db_session.flush()

        # Copy same data as new file
        shutil.copy(FIXTURES / "repcount_export.csv", csv_dir / "workout2.csv")
        sync_repcount(db_session, settings)
        db_session.flush()

        # Should still be 10 records (upserted, not duplicated)
        assert db_session.query(RepCountWorkout).count() == 10
